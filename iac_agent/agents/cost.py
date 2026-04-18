from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.cost import COST_PROMPT
from iac_agent.tools.cost import compare_costs, estimate_cost, get_pricing
from iac_agent.tools.terraform import terraform_show


cost_agent = LlmAgent(
    name="cost_agent",
    model=get_model(),
    description="Estimates cloud infrastructure costs before provisioning. Compares current vs proposed costs. Identifies cost optimization opportunities across AWS, GCP, Azure.",
    instruction=COST_PROMPT,
    tools=[estimate_cost, compare_costs, get_pricing, terraform_show],
    output_key="cost_estimate",
)
