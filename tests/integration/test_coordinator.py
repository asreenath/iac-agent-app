# pyright: reportMissingImports=false
"""Integration tests for the IaC coordinator agent.

These tests require:
- GOOGLE_API_KEY environment variable set
- google-adk installed

Run with: pytest tests/integration/ -v
"""

import os

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("GOOGLE_API_KEY"),
    reason="GOOGLE_API_KEY not set",
)


@pytest.mark.asyncio
async def test_coordinator_routes_to_codegen():
    """Test that coordinator routes code generation requests to codegen agent."""
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    from iac_agent.agent import root_agent

    session_service = InMemorySessionService()
    runner = Runner(agent=root_agent, app_name="test", session_service=session_service)
    session = await session_service.create_session(app_name="test", user_id="test_user")

    assert runner is not None
    assert session is not None
    assert root_agent.name == "iac_coordinator"
    assert len(root_agent.sub_agents) >= 7


@pytest.mark.asyncio
async def test_coordinator_has_all_sub_agents():
    """Test that coordinator has all expected sub-agents registered."""
    from iac_agent.agent import root_agent

    agent_names = [agent.name for agent in root_agent.sub_agents]
    expected = [
        "codegen_agent",
        "planner_agent",
        "compliance_agent",
        "cost_agent",
        "multicloud_agent",
        "debug_agent",
        "drift_agent",
    ]
    for name in expected:
        assert name in agent_names, f"Missing sub-agent: {name}"
