# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from google.adk.agents import LlmAgent, LoopAgent

from iac_agent.config import get_model
from iac_agent.prompts.codegen import CODEGEN_PROMPT
from iac_agent.prompts.compliance import COMPLIANCE_PROMPT
from iac_agent.tools.filesystem import list_directory, read_file, write_file
from iac_agent.tools.terraform import terraform_fmt, terraform_validate

# Pipeline-local agent instances (ADK agents can only have one parent)
_review_codegen = LlmAgent(
    name="review_codegen",
    model=get_model(),
    description="Generates Terraform/OpenTofu HCL code for the review pipeline.",
    instruction=CODEGEN_PROMPT,
    tools=[read_file, write_file, list_directory, terraform_fmt, terraform_validate],
    output_key="generated_code",
)

code_reviewer = LlmAgent(
    name="code_reviewer",
    model=get_model(),
    description="Reviews generated Terraform code for quality, security, and best practices. Provides actionable feedback or approves.",
    instruction=(
        "You are a senior Terraform code reviewer. Review the generated_code from session state. "
        "Check for: 1) Security issues (open security groups, public S3 buckets, missing encryption) "
        "2) Best practices (proper naming, modules, variable usage) 3) Cost efficiency "
        "(right-sized instances, reserved capacity). If the code passes all checks, call the "
        "exit_loop tool. If issues found, provide specific feedback in your response that the "
        "codegen agent can act on. Reference this compliance baseline as needed: "
        f"{COMPLIANCE_PROMPT}"
    ),
    output_key="review_feedback",
)


review_pipeline = LoopAgent(
    name="review_pipeline",
    description="Iterative code review pipeline: generates Terraform code, reviews it, and refines until quality standards are met (max 3 iterations). Use for high-quality code generation with built-in review.",
    max_iterations=3,
    sub_agents=[_review_codegen, code_reviewer],
)
