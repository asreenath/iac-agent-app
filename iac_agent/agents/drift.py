from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.drift import DRIFT_PROMPT
from iac_agent.tools.cloud import get_cloud_status
from iac_agent.tools.state import compare_state_snapshots, save_state_snapshot
from iac_agent.tools.terraform import terraform_plan, terraform_refresh, terraform_state_list


drift_agent = LlmAgent(
    name="drift_agent",
    model=get_model(),
    description="Detects infrastructure drift by comparing actual cloud state against declared Terraform state. Reports discrepancies with severity ratings and recommends remediation actions.",
    instruction=DRIFT_PROMPT,
    tools=[terraform_plan, terraform_refresh, terraform_state_list, get_cloud_status, compare_state_snapshots, save_state_snapshot],
    output_key="drift_report",
)
