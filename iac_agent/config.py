"""Centralized model configuration for the IaC agent app.

Uses LiteLLM proxy models (default: deepseek-chat via litellm proxy).
Configure your LiteLLM proxy endpoint via LITELLM_MODEL_LIST environment variable
or use direct model provider endpoints (openai/azure/anthropic/etc).

Common DeepSeek models via LiteLLM proxy:
  deepseek-chat        128K context (via litellm proxy: bedrock/deepseek-v3-2)
  deepseek-coder       128K context
  deepseek-v3-2        Latest DeepSeek model
  
Other models via LiteLLM proxy:
  gpt-4o               OpenAI GPT-4o
  claude-3-5-sonnet    Anthropic Claude (if configured)
  gemini-pro           Google Gemini
"""

from __future__ import annotations

import os

# Remove GitHub Copilot specific configuration
# LiteLLM will use default configuration or environment variables
from google.adk.models.lite_llm import LiteLlm

# Default to DeepSeek via LiteLLM proxy
DEFAULT_MODEL = os.getenv(
    "IAC_AGENT_MODEL", "deepseek-chat"
)
COORDINATOR_MODEL = os.getenv(
    "IAC_COORDINATOR_MODEL", "deepseek-chat"
)
LITELLM_PROXY_URL = os.getenv("LITELLM_PROXY_URL", "")
LITELLM_PROXY_API_KEY = os.getenv("LITELLM_PROXY_API_KEY", "")


def _proxy_kwargs(model: str) -> dict:
    # LiteLLM proxy requires: openai/ prefix (routes via OpenAI-compatible endpoint),
    # api_base (proxy URL), api_key (proxy master key for auth).
    if not LITELLM_PROXY_URL:
        return {"model": model}
    prefixed = model if "/" in model else f"openai/{model}"
    return {"model": prefixed, "api_base": LITELLM_PROXY_URL, "api_key": LITELLM_PROXY_API_KEY}


def get_model(override: str | None = None) -> LiteLlm:
    return LiteLlm(**_proxy_kwargs(override or DEFAULT_MODEL))


def get_coordinator_model() -> LiteLlm:
    return LiteLlm(**_proxy_kwargs(COORDINATOR_MODEL))
