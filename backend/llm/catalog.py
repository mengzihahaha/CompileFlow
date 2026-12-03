"""Conservative, editable presets, not a promise that every account has every model."""

from config import settings
from llm.models import ModelCapabilities, ModelConnection


PROVIDERS = {
    "deepseek": ("DeepSeek", "https://api.deepseek.com", "deepseek-chat"),
    "openai": ("OpenAI", "https://api.openai.com/v1", "gpt-4.1-mini"),
    "qwen": ("千问 / 阿里云百炼", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "gemini": ("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.5-flash"),
    "anthropic": ("Anthropic Claude", "https://api.anthropic.com/v1", "claude-sonnet-4-6"),
    "ollama": ("Ollama 本地模型", "http://localhost:11434/v1", "llama3.2"),
    "custom": ("自定义 OpenAI 兼容接口", "", ""),
    "mock": ("Mock 离线演示", "", "reasoningflow-mock"),
}

TEXT = ModelCapabilities(structured_output="json_object", tool_calling=True, streaming=True)
VISION = ModelCapabilities(image_input=True, structured_output="json_schema", tool_calling=True, streaming=True)
MODEL_PRESETS: dict[str, dict[str, ModelCapabilities]] = {
    "deepseek": {name: TEXT.model_copy(update={"thinking": True}) for name in (
        "deepseek-chat", "deepseek-reasoner", "deepseek-flash",
    )},
    "openai": {
        "gpt-4.1-mini": VISION,
        "gpt-4.1": VISION,
        "gpt-4o": VISION,
        "o3": VISION.model_copy(update={"thinking": True}),
    },
    "qwen": {
        "qwen-plus": TEXT.model_copy(update={"thinking": True}),
        "qwen-max": TEXT,
        "qwen-vl-plus": VISION.model_copy(update={"structured_output": "json_object"}),
        "qwen-vl-max": VISION.model_copy(update={"structured_output": "json_object"}),
    },
    "gemini": {
        "gemini-2.5-flash": VISION.model_copy(update={"thinking": True}),
        "gemini-2.5-pro": VISION.model_copy(update={"thinking": True}),
    },
    "anthropic": {
        "claude-sonnet-4-6": VISION.model_copy(update={"thinking": True}),
        "claude-haiku-4-5": VISION,
    },
    "ollama": {"llama3.2": ModelCapabilities(streaming=True), "gemma3": ModelCapabilities(image_input=True, streaming=True)},
    "mock": {"reasoningflow-mock": ModelCapabilities(thinking=True, structured_output="json_object", streaming=False)},
}


def resolve_connection(connection: ModelConnection) -> tuple[str, str, ModelCapabilities]:
    _, default_url, default_model = PROVIDERS[connection.provider]
    model = connection.model or default_model
    base_url = connection.base_url or default_url
    if connection.provider == "deepseek" and not connection.base_url:
        base_url = settings.deepseek_base_url
    caps = connection.capabilities
    if caps is None:
        caps = MODEL_PRESETS.get(connection.provider, {}).get(model, ModelCapabilities())
    return base_url, model, caps.model_copy()


def model_catalog() -> dict:
    default = {
        "provider": settings.llm_provider,
        "model": settings.deepseek_model if settings.llm_provider == "deepseek" else settings.llm_model,
    }
    if settings.llm_provider == "mock":
        default["model"] = "reasoningflow-mock"
    selected = ModelConnection(
        provider=settings.llm_provider, model=default["model"],
        base_url=(settings.deepseek_base_url if settings.llm_provider == "deepseek" else settings.llm_base_url) or None,
    )
    base_url, model, capabilities = resolve_connection(selected)
    default.update(model=model, base_url=base_url, capabilities=capabilities.model_dump())
    return {
        "default": default,
        "providers": [
            {
                "id": provider, "label": label, "base_url": url, "default_model": model,
                "models": [
                    {"id": name, "capabilities": caps.model_dump()}
                    for name, caps in MODEL_PRESETS.get(provider, {}).items()
                ],
            }
            for provider, (label, url, model) in PROVIDERS.items()
        ],
        "notice": "能力标记来自预设或你的配置；文字连接测试不代表已验证看图能力。模型是否可用以账户权限及服务商返回为准。",
    }
