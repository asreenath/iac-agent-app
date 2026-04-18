"""Centralized model configuration for the IaC agent app.

Uses LiteLLM's github_copilot provider to route Claude models through
a GitHub Copilot subscription. First run triggers a one-time device code
login in the browser; tokens are cached at ~/.config/litellm/github_copilot/
and auto-refresh thereafter.

Available models (github_copilot/ prefix):
  claude-sonnet-4.5    128K context, 16K output
  claude-sonnet-4      128K context, 16K output
  claude-opus-4.5      128K context, 16K output
  claude-opus-4.6-fast 128K context, 16K output
  claude-haiku-4.5     128K context, 16K output
"""

from __future__ import annotations

import os

import litellm
from google.adk.models.lite_llm import LiteLlm

# Claude supports system messages natively; disable the default
# system-to-assistant conversion that the github_copilot provider applies.
litellm.disable_copilot_system_to_assistant = True

DEFAULT_MODEL = os.getenv(
    "IAC_AGENT_MODEL", "github_copilot/claude-sonnet-4.5"
)
COORDINATOR_MODEL = os.getenv(
    "IAC_COORDINATOR_MODEL", "github_copilot/claude-sonnet-4.5"
)


def get_model(override: str | None = None) -> LiteLlm:
    return LiteLlm(model=override or DEFAULT_MODEL)


def get_coordinator_model() -> LiteLlm:
    return LiteLlm(model=COORDINATOR_MODEL)
