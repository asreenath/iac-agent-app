from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.multicloud import MULTICLOUD_PROMPT
from iac_agent.tools.cloud import aws_cli, az_cli, gcloud_cli, get_cloud_status
from iac_agent.tools.terraform import terraform_apply, terraform_init, terraform_workspace


multicloud_agent = LlmAgent(
    name="multicloud_agent",
    model=get_model(),
    description="Coordinates infrastructure deployments across AWS, GCP, and Azure. Manages provider-specific configurations, handles cross-cloud dependencies, and ensures consistent state across environments.",
    instruction=MULTICLOUD_PROMPT,
    tools=[aws_cli, gcloud_cli, az_cli, get_cloud_status, terraform_init, terraform_apply, terraform_workspace],
    output_key="deployment_status",
)
