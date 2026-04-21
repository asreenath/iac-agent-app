# Convert Agent — Terraform HCL to Custom YAML Spec

## Overview

The `convert_agent` translates Terraform HCL configurations into a custom IaC YAML specification bound by a JSON Schema. It reads `.tf` files, maps resources and their interconnections, generates YAML conforming to the schema, and self-validates before returning output.

## Architecture

```
User Request
    │
    ▼
┌────────────────────────────────────────────────────┐
│  iac_coordinator (root_agent)                      │
│  Routes "convert terraform" requests to:           │
└────────────────────┬───────────────────────────────┘
                     ▼
┌────────────────────────────────────────────────────┐
│  convert_agent (LlmAgent)                          │
│                                                    │
│  Tools:                                            │
│    • read_file        — read .tf source files      │
│    • list_directory   — discover .tf files         │
│    • write_file       — write output .yaml files   │
│    • validate_yaml    — check against JSON Schema  │
│                                                    │
│  output_key: "converted_yaml"                      │
└────────────────────────────────────────────────────┘
```

### Agent Execution Flow

1. Agent receives a conversion request via the coordinator.
2. Uses `list_directory` / `read_file` to ingest Terraform source.
3. Translates HCL → YAML following the mapping rules in its prompt.
4. Calls `validate_yaml` with the generated YAML.
5. If validation fails, reads the error, fixes the YAML, and re-validates.
6. Returns validated YAML as its final response (stored in session state under `converted_yaml`).

## File Layout

```
iac_agent/
├── agents/convert.py           # LlmAgent definition
├── prompts/convert.py          # Conversion prompt with mapping rules
├── tools/convert.py            # validate_yaml tool
├── schemas/
│   ├── infra_spec.json         # JSON Schema (the spec contract)
│   └── examples/
│       ├── yaml/               # 4 example YAML specs
│       │   ├── 01_s3_encrypted.yaml
│       │   ├── 02_s3_sns_sqs_fanout.yaml
│       │   ├── 03_sqs_lambda_dynamodb.yaml
│       │   └── 04_s3_lambda_dynamodb_sns_pipeline.yaml
│       └── terraform/          # Equivalent Terraform for each
│           ├── 01_s3_encrypted.tf
│           ├── 02_s3_sns_sqs_fanout.tf
│           ├── 03_sqs_lambda_dynamodb.tf
│           └── 04_s3_lambda_dynamodb_sns_pipeline.tf
tests/unit/test_convert.py      # 13 unit tests
```

## YAML Spec Format (v1.0)

Top-level structure:

```yaml
version: "1.0"
metadata:
  name: <string>           # required
  description: <string>
  region: <string>         # required (AWS region)
  tags: {key: value}

variables:
  <name>:
    type: string|number|bool|list|map
    description: <string>
    default: <any>

resources:
  <logical_id>:
    type: <aws:service:resource>    # required
    description: <string>
    properties: {}                  # required, service-specific
    depends_on: [<logical_id>, ...]

connections:
  - from: <logical_id>
    to: <logical_id>
    type: event|subscribe|invoke|read|write|trigger
    config: {}

outputs:
  <name>:
    description: <string>
    value: "${resources.<id>.<attr>}"  # required
```

### Supported Resource Types

| Type | Maps From (Terraform) |
|------|----------------------|
| `aws:s3:bucket` | `aws_s3_bucket` + versioning/encryption/lifecycle/public_access resources |
| `aws:sqs:queue` | `aws_sqs_queue` |
| `aws:sns:topic` | `aws_sns_topic` |
| `aws:lambda:function` | `aws_lambda_function` |
| `aws:dynamodb:table` | `aws_dynamodb_table` |
| `aws:iam:role` | `aws_iam_role` |
| `aws:iam:policy` | `aws_iam_role_policy` / `aws_iam_policy` |
| `aws:s3:bucket_notification` | `aws_s3_bucket_notification` |
| `aws:sns:subscription` | `aws_sns_topic_subscription` |
| `aws:sqs:queue_policy` | `aws_sqs_queue_policy` |
| `aws:lambda:event_source_mapping` | `aws_lambda_event_source_mapping` |
| `aws:lambda:permission` | `aws_lambda_permission` |

### Connection Types

| Type | Meaning |
|------|---------|
| `event` | Source emits events consumed by target (e.g., S3 → SNS) |
| `subscribe` | Target subscribes to source messages (e.g., SNS → SQS) |
| `invoke` | Source directly invokes target (e.g., S3 → Lambda) |
| `trigger` | Source triggers target execution (e.g., SQS → Lambda event source mapping) |
| `read` | Source reads data from target |
| `write` | Source writes data to target (e.g., Lambda → DynamoDB) |

## Key Conversion Rules

1. **Resource merging**: Related Terraform resources merge into one YAML resource (e.g., `aws_s3_bucket` + `aws_s3_bucket_versioning` + `aws_s3_bucket_server_side_encryption_configuration` → single `aws:s3:bucket` with nested properties).

2. **IAM flattening**: `jsonencode()` policy documents become structured YAML with `statements[].effect/actions/resources`.

3. **Reference syntax**: Terraform `aws_sqs_queue.orders.arn` → `${resources.orders_queue.arn}`.

4. **Variable references**: Terraform `var.batch_size` → `${variables.batch_size}`.

5. **Connection inference**: The agent identifies event patterns (S3 notifications, SNS subscriptions, SQS triggers, Lambda event source mappings) and creates explicit `connections` entries.

## Validate YAML Tool

**Signature**: `async def validate_yaml(yaml_content: str, tool_context: ToolContext) -> str`

**Behavior**:
- Parses YAML with `yaml.safe_load`
- Validates against `iac_agent/schemas/infra_spec.json` using `jsonschema`
- Returns `"Validation PASSED: ..."` on success
- Returns `"Validation FAILED at [path]: message"` on failure with:
  - Exact path to the failing field
  - Schema path showing which constraint failed
  - First 200 chars of the failing value

This gives the agent actionable feedback to self-correct without human intervention.

## Examples

### Example 1: Simple S3 Bucket

**Input** (Terraform): Bucket with versioning, KMS encryption, lifecycle rules, public access block.

**Output** (YAML): Single `aws:s3:bucket` resource with all configuration nested under `properties`.

### Example 2: S3 → SNS → SQS Fan-out

**Input**: 7 Terraform resources (bucket, topic, 2 queues, 2 subscriptions, notification config, queue policies).

**Output**: All resources + 3 connections showing the event fan-out pattern.

### Example 3: SQS → Lambda → DynamoDB

**Input**: 8 Terraform resources (table, 2 queues, role, policy, function, event source mapping).

**Output**: Resources with IAM flattened + connections showing trigger/write patterns.

### Example 4: Full Pipeline (S3 → Lambda → DynamoDB + SNS)

**Input**: 11 Terraform resources spanning all 5 AWS services.

**Output**: Complete multi-service architecture with 4 connections representing the data flow pipeline.

## Testing

```bash
# Run convert agent tests
pytest tests/unit/test_convert.py -v

# Run all unit tests
pytest tests/unit/ -v
```

Tests cover:
- Valid YAML passes validation (minimal and full specs)
- Missing required fields caught (`metadata`, `resources`)
- Invalid resource types rejected
- Invalid connection types rejected
- Malformed YAML handled gracefully (no crash)
- Non-object YAML rejected
- Wrong schema version rejected
- Additional properties rejected (strict schema)
- Agent correctly wired into root_agent
- Agent has expected tools and output_key

## Usage

### Via API

```bash
curl -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user1",
    "session_id": "convert-session-1",
    "message": "Convert the terraform in iac_agent/schemas/examples/terraform/02_s3_sns_sqs_fanout.tf to our YAML spec"
  }'
```

### Via ADK Web UI

```bash
.venv/bin/adk web --port 8001 --session_service_uri "memory://" .
# Open http://localhost:8001 → select iac_agent → chat
```

## Extending

### Adding New Resource Types

1. Add the type string to the `enum` in `iac_agent/schemas/infra_spec.json` under `definitions.Resource.properties.type.enum`.
2. Add the mapping to the `RESOURCE TYPE MAPPING` section in `iac_agent/prompts/convert.py`.
3. Create a new example pair (YAML + Terraform) demonstrating the resource.
4. Add a test case in `tests/unit/test_convert.py`.

### Adding New Connection Types

1. Add to the `enum` in `definitions.Connection.properties.type.enum` in the schema.
2. Document the semantics in the prompt.

### Pipeline Integration

To chain conversion with validation/review, create a pipeline in `iac_agent/pipelines/convert.py`:

```python
from google.adk.agents import SequentialAgent

convert_pipeline = SequentialAgent(
    name="convert_pipeline",
    sub_agents=[_convert_stage, _review_stage],
)
```

Use private agent copies (ADK one-parent constraint) with `_convert_*` prefixed names.
