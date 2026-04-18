from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.planner import PLANNER_PROMPT
from iac_agent.tools.filesystem import read_file
from iac_agent.tools.terraform import terraform_plan, terraform_show


planner_agent = LlmAgent(
    name="planner_agent",
    model=get_model(),
    description="Runs terraform plan, interprets output, and explains infrastructure changes in human-readable format. Flags risky changes like security group modifications, IAM changes, and data deletion.",
    instruction=PLANNER_PROMPT,
    tools=[terraform_plan, terraform_show, read_file],
    output_key="plan_analysis",
)
