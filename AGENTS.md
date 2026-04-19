# IaC Agent App - Agent Guidance

## Core Commands

### Package Management
```bash
uv sync                  # install deps (NOT pip install)
uv add <package>         # add new dep (NOT pip install)
# lock file: uv.lock  (no requirements.txt)
```

### Run & Test
```bash
# Dev server (reload enabled, binds 0.0.0.0:8000 by default)
python main.py           # HOST/PORT env vars override defaults

curl http://localhost:8000/health

# Unit tests only (no external deps needed)
pytest tests/unit/ -v

# All tests (integration tests auto-skip without GOOGLE_API_KEY)
pytest tests/ -v

# Single test
pytest tests/unit/test_tools.py::test_terraform_validate -v
```

### Pre-Commit Verification
```bash
pytest tests/unit/          # must pass
python -c "from iac_agent.agent import root_agent; print(root_agent.name)"  # import check
git status | grep -E '\.env|\.tfstate|\.adk/'  # no secrets staged
```

## Architecture

### Entry Points
- `main.py` — FastAPI app; imports `root_agent` from `iac_agent.agent`, wraps in ADK `Runner`
- `iac_agent/agent.py` — defines `root_agent` (LlmAgent named `iac_coordinator`)
- POST `/run` → `runner.run_async()` — sync agent invocation
- POST `/run_sse` → `runner.run_sse()` — streaming

### Package Layout
```
iac_agent/
├── agent.py        # root_agent definition (LlmAgent with sub_agents)
├── config.py       # get_model() / get_coordinator_model() → LiteLlm instances
├── agents/         # 7 specialist LlmAgents (codegen, planner, compliance, cost, multicloud, debug, drift)
├── pipelines/      # SequentialAgent (deploy, review), ParallelAgent (audit), LoopAgent (review)
├── prompts/        # prompt string constants, one per agent + coordinator
└── tools/          # async tool functions: terraform.py, filesystem.py, compliance.py, cost.py, cloud.py, state.py
```

### Agent Patterns
- All agents: `LlmAgent` from `google.adk.agents`, with `tools=[...]` and `output_key="..."`.
- `output_key` writes the agent's final response into `tool_context.state[output_key]` — used to pass data between pipeline stages.
- **ADK agents can only have one parent.** Pipelines instantiate private copies with prefixed names (`_deploy_*`, `_audit_*`, `_review_*`) rather than reusing the shared singleton agents from `agents/`.
- Sub-agents list on `root_agent` includes both `LlmAgent` specialists AND pipeline agents (`deploy_pipeline`, `audit_pipeline`, `review_pipeline`).

### Pipeline Types
| Pipeline | ADK type | Behaviour |
|----------|----------|-----------|
| `deploy_pipeline` | `SequentialAgent` | codegen → compliance → plan |
| `audit_pipeline` | `SequentialAgent` wrapping `ParallelAgent` | parallel (compliance + cost + drift) → aggregate |
| `review_pipeline` | `LoopAgent` (max 3) | codegen → code review, loops until reviewer calls `exit_loop` |

### Model Configuration
- `config.py` reads `IAC_AGENT_MODEL` and `IAC_COORDINATOR_MODEL` env vars; defaults to `deepseek-chat`.
- Returns `LiteLlm(model=...)` from `google.adk.models.lite_llm`.
- Any LiteLLM-supported model string works (e.g. `openai/gpt-4o`, `anthropic/claude-3-5-sonnet`).
- For LiteLLM proxy: set `LITELLM_PROXY_URL`; model names must omit provider prefix.

### Unwired Tools
`iac_agent/tools/terraform.py` defines functions not currently wired into any agent: `terraform_init`, `terraform_apply`, `terraform_output`, `terraform_workspace`, `terraform_state_show`. They work but are not in any agent's `tools=[]` list. Wire them before using.

## Codebase Conventions

- **No linter/formatter configured.** No ruff, black, mypy, or flake8 config exists. No CI workflows or pre-commit hooks.
- **Pyright suppression on every tool/pipeline file:** `# pyright: reportMissingImports=false` (and sometimes `reportAttributeAccessIssue=false`). This is because `google.adk` types are incomplete. Preserve these comments.
- **All tool functions are `async`** and accept `tool_context: ToolContext` as their last parameter.
- **Unused `tool_context`** is explicitly deleted (`del tool_context`) in tools that don't write to state—follow this pattern.

## Testing

### pytest-asyncio strict mode (v1.3.0)
Every async test **must** have `@pytest.mark.asyncio` — no auto-detection.
```python
@pytest.mark.asyncio
async def test_my_tool(mock_tool_context):
    ...
```

### Test Structure
- `tests/unit/test_tools.py` — only test file; contains `mock_tool_context` fixture inline (no conftest.py).
- `tests/integration/test_coordinator.py` — structural checks only; auto-skipped unless `GOOGLE_API_KEY` is set.

### Mock Patterns
```python
# terraform/compliance/cloud/cost tools → mock asyncio.create_subprocess_exec
with patch("asyncio.create_subprocess_exec") as mock_exec:
    mock_process = AsyncMock()
    mock_process.communicate.return_value = (b'output', b'')
    mock_process.returncode = 0
    mock_exec.return_value = mock_process

# filesystem tools → mock builtins.open

# tool_context fixture (defined in test_tools.py, not conftest)
@pytest.fixture
def mock_tool_context():
    ctx = MagicMock()
    ctx.state = {}
    return ctx
```

## Environment & External Dependencies

### `.env` (copy from `.env.example`)
| Var | Required | Notes |
|-----|----------|-------|
| `IAC_AGENT_MODEL` | No | default: `deepseek-chat` |
| `IAC_COORDINATOR_MODEL` | No | default: `deepseek-chat` |
| `LITELLM_PROXY_URL` | Conditional | if using LiteLLM proxy |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | For AWS tools | |
| `GOOGLE_CLOUD_PROJECT` | For GCP tools | |
| `INFRACOST_API_KEY` | For cost tools | |

### External CLIs (tools fail gracefully with returncode 127 if missing)
- `terraform` — required for all terraform tools
- `tfsec` — compliance scanning (`run_tfsec`)
- `checkov` — policy-as-code scanning (`run_checkov`)
- `opa` — custom OPA/Rego policy evaluation (`check_policy`)
- `infracost` — cost estimation (`estimate_cost`, `compare_costs`)
- `aws` / `gcloud` / `az` — cloud CLI wrappers in `tools/cloud.py`

## Known Stubs & Gaps
- `get_pricing()` in `tools/cost.py` is **not implemented** — returns a stub JSON telling the caller to integrate a pricing API. Do not rely on it for real cost data.
- `tests/integration/` only has structural checks; no live agent routing tests exist yet.
- Integration test skip key is `GOOGLE_API_KEY` (not any model key) — it gates ADK session creation.

## Adding Agents / Tools

### New Agent
1. `iac_agent/agents/{name}.py` — define `LlmAgent` with `tools`, `instruction`, `output_key`
2. `iac_agent/prompts/{name}.py` — define prompt constant
3. `iac_agent/agent.py` — add to `root_agent.sub_agents`
4. `tests/unit/test_agents.py` — add structural test

### New Tool
1. `iac_agent/tools/{category}.py` — async function accepting `(args..., tool_context: ToolContext)`
2. Import in relevant agent's `tools=[...]`
3. Mock `asyncio.create_subprocess_exec` (or `builtins.open`) in unit test
4. If tool doesn't write to state, add `del tool_context` at the top

### New Pipeline
- Instantiate private `_pipeline_{name}_*` agent copies (ADK one-parent constraint)
- Add pipeline instance to `root_agent.sub_agents`
