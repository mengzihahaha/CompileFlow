"""Public connection settings; credentials are request-only, never run metadata."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, SecretStr, field_validator


ProviderKind = Literal["deepseek", "openai", "qwen", "gemini", "anthropic", "ollama", "custom", "mock"]


class ModelCapabilities(BaseModel):
    image_input: bool = False
    structured_output: Literal["json_schema", "json_object", "prompt"] = "prompt"
    thinking: bool = False
    streaming: bool = False
    tool_calling: bool = False
    context_window: int | None = Field(default=None, ge=1024, le=10_000_000)


class ModelConnection(BaseModel):
    provider: ProviderKind = "deepseek"
    model: str = Field(default="", max_length=200)
    base_url: str | None = Field(default=None, max_length=500)
    api_key: SecretStr | None = Field(default=None, max_length=512, exclude=True, repr=False)
    # Custom models start conservatively. The user can declare capabilities in Settings.
    capabilities: ModelCapabilities | None = None

    @field_validator("model")
    @classmethod
    def clean_model(cls, value: str) -> str:
        return value.strip()

    @field_validator("base_url")
    @classmethod
    def clean_endpoint(cls, value: str | None) -> str | None:
        if not value or not value.strip():
            return None
        value = value.strip().rstrip("/")
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("接口地址需要是完整的 http 或 https 地址")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("接口地址不能包含密码、查询参数或片段")
        return value


class ModelOperation(BaseModel):
    connection: ModelConnection | None = None
