from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.debug import DEBUG_PROMPT
from iac_agent.tools.cloud import get_cloud_logs
from iac_agent.tools.filesystem import read_file
from iac_agent.tools.terraform import (
    terraform_output,
    terraform_refresh,
    terraform_state_list,
    terraform_state_show,
)


debug_agent = LlmAgent(
    name="debug_agent",
    model=get_model(),
    description="Diagnoses terraform apply failures, state corruption, and provider errors. Analyzes error logs, inspects state, and suggests targeted fixes.",
    instruction=DEBUG_PROMPT,
    tools=[terraform_state_list, terraform_state_show, terraform_refresh, terraform_output, get_cloud_logs, read_file],
    output_key="debug_analysis",
)
