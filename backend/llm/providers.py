"""Wire adapters. Teaching code uses common messages and never vendor payloads."""

from typing import Any
import math

import httpx

from llm.base import LLMProvider, LLMResponse
from llm.errors import LLMError, http_error
from llm.models import ModelCapabilities
from llm.schema import REASONING_SCHEMA


def text_content(content: str | list[dict]) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text", "") for part in content if part.get("type") == "text")


def token_count(value) -> int:
    return max(0, int(value)) if isinstance(value, (int, float)) and math.isfinite(value) else 0


class HTTPProvider(LLMProvider):
    def __init__(
        self, *, api_key: str, base_url: str, model: str, provider: str,
        capabilities: ModelCapabilities, timeout_seconds: float = 90,
        max_tokens: int = 4096, client: httpx.AsyncClient | None = None,
    ):
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.provider_kind = provider
        self.capabilities = capabilities
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        self._client = client

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        if not self.api_key and self.provider_kind != "ollama":
            raise LLMError("尚未配置模型 API Key，请在模型设置中填写。", code="missing_api_key", status_code=503)
        if not self.base_url or (method == "POST" and not self.model):
            raise LLMError("请在模型设置中填写接口地址和模型名称。", code="missing_model", status_code=422)
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self.timeout_seconds, follow_redirects=False)
        try:
            response = await client.request(method, f"{self.base_url}/{path}", **kwargs)
            if not 200 <= response.status_code < 300:
                raise http_error(response.status_code)
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("not an object")
            return data
        except httpx.TimeoutException as exc:
            raise LLMError("模型请求超时，请减少材料或稍后重试。", code="timeout", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise LLMError("无法连接模型服务，请检查地址、网络或代理。", code="connection_failed") from exc
        except (ValueError, UnicodeError) as exc:
            raise LLMError("模型服务返回了无法解析的响应。", code="invalid_response") from exc
        finally:
            if owns_client:
                await client.aclose()

    def _check_messages(self, messages: list[dict[str, Any]]) -> None:
        has_images = any(
            isinstance(message.get("content"), list)
            and any(part.get("type") == "image_url" for part in message["content"])
            for message in messages
        )
        if has_images and not self.capabilities.image_input:
            raise LLMError("所选模型不支持图片，请选择视觉模型或配置资料识别模型。", code="unsupported_image", status_code=422)

    async def list_models(self) -> list[str]:
        data = await self._request("GET", "models", headers=self.headers())
        models = data.get("data")
        if not isinstance(models, list):
            raise LLMError("此接口未返回可用的模型列表，请手动填写模型名称。", code="invalid_model_list")
        return sorted({str(item["id"]) for item in models if isinstance(item, dict) and item.get("id")})

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key or 'ollama'}", "Content-Type": "application/json"}


class OpenAICompatibleProvider(HTTPProvider):
    async def chat(self, messages, *, thinking=False, json_output=False) -> LLMResponse:
        self._check_messages(messages)
        payload: dict[str, Any] = {
            "model": self.model, "messages": messages,
            "max_tokens": self.max_tokens, "stream": False,
        }
        enabled = thinking and self.capabilities.thinking
        if self.provider_kind == "deepseek" and self.capabilities.thinking:
            payload["thinking"] = {"type": "enabled" if enabled else "disabled"}
            if enabled:
                payload["reasoning_effort"] = "high"
        elif self.provider_kind == "qwen" and self.capabilities.thinking:
            payload["enable_thinking"] = enabled
        elif enabled and self.provider_kind in {"openai", "gemini", "custom"}:
            payload["reasoning_effort"] = "high"
        if self.provider_kind == "openai" and self.model.startswith(("o1", "o3", "o4", "gpt-5")):
            payload["max_completion_tokens"] = payload.pop("max_tokens")
        if json_output and not (self.provider_kind == "qwen" and enabled):
            if self.capabilities.structured_output == "json_schema":
                payload["response_format"] = {
                    "type": "json_schema", "json_schema": {
                        "name": "teaching_steps", "strict": True, "schema": REASONING_SCHEMA,
                    },
                }
            elif self.capabilities.structured_output == "json_object":
                payload["response_format"] = {"type": "json_object"}
        data = await self._request("POST", "chat/completions", headers=self.headers(), json=payload)
        try:
            choice = data["choices"][0]
            message = choice["message"]
            if not isinstance(message, dict):
                raise TypeError()
            content = message.get("content") or ""
            if isinstance(content, list):
                content = text_content(content)
            if not isinstance(content, str):
                raise TypeError()
            if message.get("refusal"):
                raise LLMError("模型未能完成此请求，请调整问题后重试。", code="refused")
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("模型响应缺少有效的回答内容。", code="invalid_response") from exc
        raw_usage = data.get("usage")
        usage = {key: token_count(value) for key, value in raw_usage.items() if isinstance(value, (int, float))} if isinstance(raw_usage, dict) else {}
        usage.setdefault("total_tokens", usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0))
        return LLMResponse(
            content=content, reasoning_content=message.get("reasoning_content"),
            model=data["model"] if isinstance(data.get("model"), str) else self.model,
            usage=usage,
            finish_reason=choice.get("finish_reason"),
        )


class AnthropicProvider(HTTPProvider):
    def headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}

    async def chat(self, messages, *, thinking=False, json_output=False) -> LLMResponse:
        self._check_messages(messages)
        system: list[str] = []
        turns: list[dict] = []
        for message in messages:
            content = message["content"]
            if message["role"] == "system":
                system.append(text_content(content))
                continue
            blocks = [{"type": "text", "text": content}] if isinstance(content, str) else []
            if isinstance(content, list):
                for part in content:
                    if part["type"] == "text":
                        blocks.append({"type": "text", "text": part["text"]})
                    elif part["type"] == "image_url":
                        url = part["image_url"]["url"]
                        if not url.startswith("data:image/") or ";base64," not in url:
                            raise LLMError("图片需要上传为文件，不接受远程图片地址。", code="invalid_image", status_code=422)
                        mime, data = url[5:].split(";base64,", 1)
                        blocks.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}})
            turns.append({"role": message["role"], "content": blocks})
        payload: dict[str, Any] = {
            "model": self.model, "system": "\n\n".join(system), "messages": turns,
            "max_tokens": self.max_tokens, "stream": False,
        }
        if thinking and self.capabilities.thinking:
            payload["thinking"] = {"type": "adaptive"}
            payload["output_config"] = {"effort": "high"}
        if json_output and self.capabilities.structured_output == "json_schema":
            payload.setdefault("output_config", {})["format"] = {"type": "json_schema", "schema": REASONING_SCHEMA}
        data = await self._request("POST", "messages", headers=self.headers(), json=payload)
        blocks = data.get("content")
        if not isinstance(blocks, list):
            raise LLMError("模型响应缺少有效的回答内容。", code="invalid_response")
        blocks = [block for block in blocks if isinstance(block, dict)]
        raw_usage = data.get("usage")
        usage = raw_usage if isinstance(raw_usage, dict) else {}
        prompt = sum(token_count(usage.get(key)) for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        completion = token_count(usage.get("output_tokens"))
        return LLMResponse(
            content="\n".join(b["text"] for b in blocks if b.get("type") == "text" and isinstance(b.get("text"), str)),
            reasoning_content="present" if any(b.get("type") in {"thinking", "redacted_thinking"} for b in blocks) else None,
            model=data["model"] if isinstance(data.get("model"), str) else self.model,
            usage={"prompt_tokens": prompt, "completion_tokens": completion, "total_tokens": prompt + completion},
            finish_reason=data.get("stop_reason"),
        )
