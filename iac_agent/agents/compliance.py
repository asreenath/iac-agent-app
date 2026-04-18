from google.adk.agents import LlmAgent

from iac_agent.config import get_model
from iac_agent.prompts.compliance import COMPLIANCE_PROMPT
from iac_agent.tools.compliance import check_policy, run_checkov, run_tfsec
from iac_agent.tools.filesystem import list_directory, read_file


compliance_agent = LlmAgent(
    name="compliance_agent",
    model=get_model(),
    description="Validates IaC configurations against security policies, CIS benchmarks, and organizational standards. Reports violations with severity levels and remediation guidance.",
    instruction=COMPLIANCE_PROMPT,
    tools=[run_tfsec, run_checkov, check_policy, read_file, list_directory],
    output_key="compliance_report",
)
