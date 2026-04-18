# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from google.adk.agents import LlmAgent, SequentialAgent

from iac_agent.config import get_model
from iac_agent.prompts.codegen import CODEGEN_PROMPT
from iac_agent.prompts.compliance import COMPLIANCE_PROMPT
from iac_agent.prompts.planner import PLANNER_PROMPT
from iac_agent.tools.compliance import check_policy, run_checkov, run_tfsec
from iac_agent.tools.filesystem import list_directory, read_file, write_file
from iac_agent.tools.terraform import (
    terraform_fmt,
    terraform_plan,
    terraform_show,
    terraform_validate,
)

# Pipeline-local agent instances (ADK agents can only have one parent)
_deploy_codegen = LlmAgent(
    name="deploy_codegen",
    model=get_model(),
    description="Generates Terraform/OpenTofu HCL code for the deploy pipeline.",
    instruction=CODEGEN_PROMPT,
    tools=[read_file, write_file, list_directory, terraform_fmt, terraform_validate],
    output_key="generated_code",
)

_deploy_compliance = LlmAgent(
    name="deploy_compliance",
    model=get_model(),
    description="Validates IaC configurations for the deploy pipeline.",
    instruction=COMPLIANCE_PROMPT,
    tools=[run_tfsec, run_checkov, check_policy, read_file, list_directory],
    output_key="compliance_report",
)

_deploy_planner = LlmAgent(
    name="deploy_planner",
    model=get_model(),
    description="Creates execution plan for the deploy pipeline.",
    instruction=PLANNER_PROMPT,
    tools=[terraform_plan, terraform_show, read_file],
    output_key="plan_analysis",
)

deploy_pipeline = SequentialAgent(
    name="deploy_pipeline",
    description="Sequential deployment pipeline: generates code, validates compliance, then creates an execution plan. Use this for end-to-end IaC deployment workflows.",
    sub_agents=[_deploy_codegen, _deploy_compliance, _deploy_planner],
)
