# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent

from iac_agent.config import get_model
from iac_agent.prompts.compliance import COMPLIANCE_PROMPT
from iac_agent.prompts.cost import COST_PROMPT
from iac_agent.prompts.drift import DRIFT_PROMPT
from iac_agent.tools.cloud import get_cloud_status
from iac_agent.tools.compliance import check_policy, run_checkov, run_tfsec
from iac_agent.tools.cost import compare_costs, estimate_cost, get_pricing
from iac_agent.tools.filesystem import list_directory, read_file
from iac_agent.tools.state import compare_state_snapshots, save_state_snapshot
from iac_agent.tools.terraform import (
    terraform_plan,
    terraform_refresh,
    terraform_show,
    terraform_state_list,
)

# Pipeline-local agent instances (ADK agents can only have one parent)
_audit_compliance = LlmAgent(
    name="audit_compliance",
    model=get_model(),
    description="Validates IaC configurations for the audit pipeline.",
    instruction=COMPLIANCE_PROMPT,
    tools=[run_tfsec, run_checkov, check_policy, read_file, list_directory],
    output_key="compliance_report",
)

_audit_cost = LlmAgent(
    name="audit_cost",
    model=get_model(),
    description="Estimates costs for the audit pipeline.",
    instruction=COST_PROMPT,
    tools=[estimate_cost, compare_costs, get_pricing, terraform_show],
    output_key="cost_estimate",
)

_audit_drift = LlmAgent(
    name="audit_drift",
    model=get_model(),
    description="Detects infrastructure drift for the audit pipeline.",
    instruction=DRIFT_PROMPT,
    tools=[terraform_plan, terraform_refresh, terraform_state_list, get_cloud_status, compare_state_snapshots, save_state_snapshot],
    output_key="drift_report",
)

audit_aggregator = LlmAgent(
    name="audit_aggregator",
    model=get_model(),
    description="Aggregates results from parallel compliance, cost, and drift checks into a unified audit report.",
    instruction="You are an audit report aggregator. Combine the compliance_report, cost_estimate, and drift_report from the session state into a single, prioritized audit report. Group findings by severity (critical, high, medium, low). Provide an executive summary at the top.",
    output_key="audit_report",
)


audit_pipeline = SequentialAgent(
    name="audit_pipeline",
    description="Parallel audit pipeline: runs compliance checks, cost estimation, and drift detection simultaneously, then aggregates results into a unified report. Use for comprehensive infrastructure audits.",
    sub_agents=[
        ParallelAgent(
            name="parallel_checks",
            sub_agents=[_audit_compliance, _audit_cost, _audit_drift],
        ),
        audit_aggregator,
    ],
)
