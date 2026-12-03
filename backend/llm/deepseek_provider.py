"""Backwards-compatible DeepSeek entry point over the common adapter."""

import httpx

from config import settings
from llm.catalog import MODEL_PRESETS
from llm.errors import LLMError
from llm.models import ModelCapabilities
from llm.providers import OpenAICompatibleProvider


DeepSeekError = LLMError


class DeepSeekProvider(OpenAICompatibleProvider):
    def __init__(
        self, *, api_key: str | None = None, base_url: str | None = None,
        model: str | None = None, timeout_seconds: float | None = None,
        max_tokens: int | None = None, client: httpx.AsyncClient | None = None,
        capabilities: ModelCapabilities | None = None,
    ):
        selected_model = model or settings.deepseek_model
        super().__init__(
            api_key=api_key if api_key is not None else settings.deepseek_api_key,
            base_url=base_url or settings.deepseek_base_url, model=selected_model, provider="deepseek",
            capabilities=capabilities or MODEL_PRESETS["deepseek"].get(
                selected_model, ModelCapabilities(),
            ),
            timeout_seconds=timeout_seconds or settings.deepseek_timeout_seconds,
            max_tokens=max_tokens or settings.deepseek_max_tokens, client=client,
        )
