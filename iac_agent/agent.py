from __future__ import annotations

from google.adk.agents import LlmAgent

from iac_agent.agents.codegen import codegen_agent
from iac_agent.agents.compliance import compliance_agent
from iac_agent.agents.convert import convert_agent
from iac_agent.agents.cost import cost_agent
from iac_agent.agents.debug import debug_agent
from iac_agent.agents.drift import drift_agent
from iac_agent.agents.multicloud import multicloud_agent
from iac_agent.agents.planner import planner_agent
from iac_agent.config import get_coordinator_model
from iac_agent.pipelines.audit import audit_pipeline
from iac_agent.pipelines.deploy import deploy_pipeline
from iac_agent.pipelines.review import review_pipeline
from iac_agent.prompts.coordinator import COORDINATOR_PROMPT
from iac_agent.tools.filesystem import list_directory, read_file, write_file

root_agent = LlmAgent(
    name="iac_coordinator",
    model=get_coordinator_model(),
    instruction=COORDINATOR_PROMPT,
    description="IaC multi-agent coordinator that routes tasks to specialist agents",
    sub_agents=[
        codegen_agent,
        planner_agent,
        compliance_agent,
        cost_agent,
        multicloud_agent,
        debug_agent,
        drift_agent,
        convert_agent,
        deploy_pipeline,
        audit_pipeline,
        review_pipeline,
    ],
    tools=[read_file, write_file, list_directory],
)
