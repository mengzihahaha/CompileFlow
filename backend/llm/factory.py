from config import settings
from llm.base import LLMProvider
from llm.catalog import PROVIDERS, resolve_connection
from llm.deepseek_provider import DeepSeekProvider
from llm.mock_provider import MockProvider
from llm.models import ModelConnection
from llm.providers import AnthropicProvider, OpenAICompatibleProvider


def create_llm_provider(api_key: str | None = None, *, connection: ModelConnection | None = None) -> LLMProvider:
    if connection is None:
        if settings.llm_provider == "mock":
            return MockProvider()
        if settings.llm_provider == "deepseek":
            return DeepSeekProvider(api_key=api_key)
        connection = ModelConnection(
            provider=settings.llm_provider, model=settings.llm_model,
            base_url=settings.llm_base_url or None, api_key=api_key or settings.llm_api_key or None,
        )
    if connection.provider == "mock":
        return MockProvider()
    base_url, model, capabilities = resolve_connection(connection)
    key = connection.api_key.get_secret_value().strip() if connection.api_key else ""
    if connection.provider == "deepseek":
        same_endpoint = base_url.rstrip("/") == settings.deepseek_base_url.rstrip("/")
        return DeepSeekProvider(
            api_key=key or (settings.deepseek_api_key if same_endpoint else ""),
            base_url=base_url, model=model, capabilities=capabilities,
        )
    default_url = (settings.llm_base_url or PROVIDERS.get(settings.llm_provider, ("", "", ""))[1]).rstrip("/")
    if not key and connection.provider == settings.llm_provider and base_url == default_url:
        key = settings.llm_api_key
    adapter = AnthropicProvider if connection.provider == "anthropic" else OpenAICompatibleProvider
    return adapter(
        api_key=key, base_url=base_url, model=model, provider=connection.provider,
        capabilities=capabilities, timeout_seconds=settings.deepseek_timeout_seconds,
        max_tokens=settings.deepseek_max_tokens,
    )
