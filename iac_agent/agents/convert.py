from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.convert import CONVERT_PROMPT
from iac_agent.tools.convert import validate_yaml
from iac_agent.tools.filesystem import list_directory, read_file, write_file


convert_agent = LlmAgent(
    name="convert_agent",
    model=get_model(),
    description="Converts Terraform HCL configurations into the custom IaC YAML specification. Reads .tf files, translates resources and connections, validates output against JSON Schema.",
    instruction=CONVERT_PROMPT,
    tools=[read_file, write_file, list_directory, validate_yaml],
    output_key="converted_yaml",
)
