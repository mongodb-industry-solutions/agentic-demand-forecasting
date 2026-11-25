"""LLM connection for LangGraph agents. LLM_GATEWAY picks the gateway; other settings come from the environment.

    LLM_GATEWAY  "ai-gateway" (default) or "grove"
    LLM_MODEL    model name, e.g. claude-haiku-5-5 (AI gateway) or gpt-5.4-mini (Grove)

ai-gateway: MongoDB's AI gateway, Anthropic Messages API at ai-gateway.corp.mongodb.com/anthropic/v1/messages.
    AI_GATEWAY_API_KEY  sent in the x-api-key header. Needs the corporate network (VPN when local).

grove: the Grove gateway (the Agent Engine docs' manual setup), OpenAI- or Anthropic-compatible models.
    LLM_PROVIDER   "openai" (default) or "anthropic", matching the Grove model
    GROVE_API_KEY  a Grove Legacy API key (Gateway keys are not supported yet), sent in the api-key header
    A deployed backend must be allowed to reach grove-gateway-prod.azure-api.net:443.
"""

import os
from collections.abc import Mapping
from functools import cached_property
from typing import Any

from anthropic import Omit
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

AI_GATEWAY_ANTHROPIC_BASE_URL = "https://ai-gateway.corp.mongodb.com/anthropic"
GROVE_OPENAI_BASE_URL = "https://grove-gateway-prod.azure-api.net/grove-foundry-prod/openai/v1"
GROVE_ANTHROPIC_BASE_URL = "https://grove-gateway-prod.azure-api.net/grove-foundry-prod/anthropic"
GATEWAYS = ("ai-gateway", "grove")
API_KEY_SETTING = {"ai-gateway": "AI_GATEWAY_API_KEY", "grove": "GROVE_API_KEY"}
PROVIDERS = ("openai", "anthropic")
REQUEST_TIMEOUT_S = 60
MAX_RETRIES = 1


class LLMNotConfiguredError(RuntimeError):
    """The LLM settings are missing or invalid. Messages name settings, never their values."""


class ChatAIGatewayAnthropic(ChatAnthropic):
    """Anthropic chat model through MongoDB's AI gateway, authenticated with an x-api-key header.

    Example:
        ChatAIGatewayAnthropic(model="claude-haiku-5-5", api_key=ai_gateway_api_key)
    """

    def __init__(self, *, api_key: str, **kwargs: Any) -> None:
        super().__init__(api_key=api_key, base_url=AI_GATEWAY_ANTHROPIC_BASE_URL, **kwargs)

    @cached_property
    def _client_params(self) -> dict[str, Any]:
        # The Anthropic SDK sends api_key as an Authorization bearer token; the gateway expects x-api-key.
        params = ChatAnthropic._client_params.func(self)
        params["default_headers"] = {
            **params["default_headers"],
            "x-api-key": self.anthropic_api_key.get_secret_value(),
            "Authorization": Omit(),
        }
        return params


class ChatGroveOpenAI(ChatOpenAI):
    """OpenAI-compatible chat model authenticated through Grove.

    Example:
        ChatGroveOpenAI(model="gpt-5.4-mini", api_key=grove_api_key)
    """

    def __init__(self, *, api_key: str, default_headers: Mapping[str, str] | None = None, **kwargs: Any) -> None:
        headers = dict(default_headers or {})
        headers["api-key"] = api_key
        super().__init__(api_key=api_key, base_url=GROVE_OPENAI_BASE_URL, default_headers=headers, **kwargs)


class ChatGroveAnthropic(ChatAnthropic):
    """Anthropic-compatible chat model authenticated through Grove.

    Example:
        ChatGroveAnthropic(model="claude-sonnet-5", api_key=grove_api_key)
    """

    def __init__(self, *, api_key: str, default_headers: Mapping[str, str] | None = None, **kwargs: Any) -> None:
        headers = dict(default_headers or {})
        headers["api-key"] = api_key
        super().__init__(api_key=api_key, base_url=GROVE_ANTHROPIC_BASE_URL, default_headers=headers, **kwargs)


def build_chat_model() -> BaseChatModel:
    """Chat model for the configured gateway; raises LLMNotConfiguredError if settings are missing."""
    gateway = os.getenv("LLM_GATEWAY", "ai-gateway").strip().lower()
    if gateway not in GATEWAYS:
        raise LLMNotConfiguredError(f"LLM_GATEWAY must be one of {', '.join(GATEWAYS)}.")
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if gateway == "grove" and provider not in PROVIDERS:
        raise LLMNotConfiguredError(f"LLM_PROVIDER must be one of {', '.join(PROVIDERS)}.")
    key_setting = API_KEY_SETTING[gateway]
    missing = [name for name in ("LLM_MODEL", key_setting) if not os.getenv(name)]
    if missing:
        raise LLMNotConfiguredError(f"AI suggestions need {' and '.join(missing)} in backend/.env.")

    if gateway == "ai-gateway":
        model_class = ChatAIGatewayAnthropic
    else:
        model_class = ChatGroveOpenAI if provider == "openai" else ChatGroveAnthropic
    return model_class(
        model=os.environ["LLM_MODEL"],
        api_key=os.environ[key_setting],
        timeout=REQUEST_TIMEOUT_S,
        max_retries=MAX_RETRIES,
    )
