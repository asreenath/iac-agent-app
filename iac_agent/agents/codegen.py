from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.codegen import CODEGEN_PROMPT
from iac_agent.tools.filesystem import list_directory, read_file, write_file
from iac_agent.tools.terraform import terraform_fmt, terraform_validate


codegen_agent = LlmAgent(
    name="codegen_agent",
    model=get_model(),
    description="Generates Terraform/OpenTofu HCL code from natural language requirements. Handles modules, variables, outputs, and provider configurations for AWS, GCP, Azure.",
    instruction=CODEGEN_PROMPT,
    tools=[read_file, write_file, list_directory, terraform_fmt, terraform_validate],
    output_key="generated_code",
)
