import json
import os
import sys
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings
from llm.base import LLMResponse
from llm.errors import LLMError
from llm.factory import create_llm_provider
from llm.models import ModelCapabilities, ModelConnection
from llm.providers import AnthropicProvider, OpenAICompatibleProvider
from main import app
from reasoning.models import RunRequest


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_qwen_thinking_avoids_incompatible_native_json_option(self):
        captured = {}

        def handler(request):
            captured.update(json.loads(request.content))
            return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="test-secret", base_url="https://example.test/v1", model="qwen-plus", provider="qwen",
                capabilities=ModelCapabilities(thinking=True, structured_output="json_object"), client=client,
            )
            await provider.chat([{"role": "user", "content": "Return JSON"}], thinking=True, json_output=True)
        self.assertTrue(captured["enable_thinking"])
        self.assertNotIn("response_format", captured)

    async def test_json_schema_and_usage_fallback(self):
        captured = {}

        def handler(request):
            captured.update(json.loads(request.content))
            return httpx.Response(200, json={
                "choices": [{"message": {"content": "{}"}}],
                "usage": {"prompt_tokens": 2, "completion_tokens": 3},
            })

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="test-secret", base_url="https://example.test/v1", model="gpt-4.1-mini", provider="openai",
                capabilities=ModelCapabilities(structured_output="json_schema"), client=client,
            )
            result = await provider.chat([{"role": "user", "content": "Return JSON"}], json_output=True)
        self.assertEqual(captured["response_format"]["type"], "json_schema")
        self.assertTrue(captured["response_format"]["json_schema"]["strict"])
        self.assertEqual(result.usage["total_tokens"], 5)

    async def test_model_list_does_not_require_model_name(self):
        def handler(request):
            self.assertEqual(request.method, "GET")
            return httpx.Response(200, json={"data": [{"id": "available-model"}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="test-secret", base_url="https://example.test/v1", model="", provider="custom",
                capabilities=ModelCapabilities(), client=client,
            )
            self.assertEqual(await provider.list_models(), ["available-model"])

    async def test_compatible_text_model_omits_vendor_options(self):
        captured = {}

        def handler(request):
            captured.update(json.loads(request.content))
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}], "usage": {"total_tokens": 2}})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="test-secret", base_url="https://example.test/v1", model="local-text", provider="custom",
                capabilities=ModelCapabilities(), client=client,
            )
            response = await provider.chat([{"role": "user", "content": "test"}], thinking=True, json_output=True)
        self.assertEqual(response.content, "ok")
        self.assertNotIn("thinking", captured)
        self.assertNotIn("reasoning_effort", captured)
        self.assertNotIn("response_format", captured)

    async def test_image_is_rejected_before_text_only_http_call(self):
        def handler(_):
            self.fail("A text-only endpoint must not receive the image")

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="test-secret", base_url="https://example.test/v1", model="text", provider="custom",
                capabilities=ModelCapabilities(), client=client,
            )
            with self.assertRaises(LLMError) as caught:
                await provider.chat([{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}}]}])
        self.assertEqual(caught.exception.code, "unsupported_image")

    async def test_anthropic_translates_blocks_and_counts_cached_tokens(self):
        captured = {}

        def handler(request):
            self.assertEqual(request.url.path, "/v1/messages")
            self.assertEqual(request.headers["x-api-key"], "test-secret")
            captured.update(json.loads(request.content))
            return httpx.Response(200, json={
                "model": "claude-test", "content": [{"type": "text", "text": "ok"}],
                "usage": {"input_tokens": 3, "output_tokens": 2, "cache_read_input_tokens": 4},
            })

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = AnthropicProvider(
                api_key="test-secret", base_url="https://example.test/v1", model="claude-test", provider="anthropic",
                capabilities=ModelCapabilities(image_input=True, structured_output="json_schema"), client=client,
            )
            result = await provider.chat([
                {"role": "system", "content": "Teaching instructions"},
                {"role": "user", "content": [
                    {"type": "text", "text": "Read this"},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}},
                ]},
            ], json_output=True)
        self.assertEqual(captured["system"], "Teaching instructions")
        self.assertEqual(captured["messages"][0]["content"][1]["source"]["media_type"], "image/png")
        self.assertEqual(captured["output_config"]["format"]["type"], "json_schema")
        self.assertEqual(result.usage["total_tokens"], 9)

    async def test_upstream_error_never_echoes_secret(self):
        def handler(_):
            return httpx.Response(401, text='bad key test-secret-do-not-leak')

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="test-secret-do-not-leak", base_url="https://example.test/v1", model="x", provider="custom",
                capabilities=ModelCapabilities(), client=client,
            )
            with self.assertRaises(LLMError) as caught:
                await provider.chat([{"role": "user", "content": "test"}])
        self.assertNotIn("test-secret", str(caught.exception))
        self.assertEqual(caught.exception.code, "invalid_api_key")

    def test_explicit_provider_overrides_mock_and_key_is_not_exported(self):
        connection = ModelConnection(provider="openai", model="gpt-4.1-mini", api_key="test-secret")
        with patch.object(settings, "llm_provider", "mock"):
            provider = create_llm_provider(connection=connection)
        self.assertEqual(provider.provider_kind, "openai")
        self.assertEqual(provider.api_key, "test-secret")
        request = RunRequest(question="test question", connection=connection, api_key="legacy-secret")
        self.assertNotIn("test-secret", str(connection.model_dump()))
        self.assertNotIn("legacy-secret", repr(request))
        self.assertNotIn("api_key", request.model_dump())

    def test_server_key_is_not_forwarded_to_different_base_url(self):
        with patch.object(settings, "deepseek_api_key", "server-secret"):
            provider = create_llm_provider(connection=ModelConnection(
                provider="deepseek", base_url="https://example.test/v1",
            ))
        self.assertEqual(provider.api_key, "")

    def test_default_generic_server_key_is_available_only_at_its_endpoint(self):
        with patch.object(settings, "llm_provider", "openai"), patch.object(settings, "llm_api_key", "server-secret"), patch.object(settings, "llm_base_url", ""):
            same = create_llm_provider(connection=ModelConnection(provider="openai", model="gpt-4.1-mini"))
            other = create_llm_provider(connection=ModelConnection(provider="openai", model="gpt-4.1-mini", base_url="https://other.test/v1"))
        self.assertEqual(same.api_key, "server-secret")
        self.assertEqual(other.api_key, "")


class ModelApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_catalog_never_returns_server_credentials(self):
        with patch.object(settings, "deepseek_api_key", "server-secret"):
            result = self.client.get("/api/v1/models/catalog")
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("server-secret", result.text)
        self.assertIn("anthropic", [item["id"] for item in result.json()["providers"]])

    def test_connection_check_does_not_return_model_text_or_key(self):
        class Provider:
            provider_kind = "custom"
            capabilities = ModelCapabilities()

            async def chat(self, *_, **__):
                return LLMResponse(content="test-secret was repeated by upstream", model="test-model")

        with patch("llm.routes.create_llm_provider", return_value=Provider()):
            result = self.client.post("/api/v1/models/test", json={"connection": {
                "provider": "custom", "model": "test-model", "api_key": "test-secret",
            }})
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()["ok"])
        self.assertNotIn("test-secret", result.text)

    def test_invalid_request_does_not_echo_credentials(self):
        result = self.client.post("/api/v1/models/test", json={"connection": {
            "provider": "custom", "api_key": "test-secret", "base_url": "https://example.test?key=test-secret",
        }})
        self.assertEqual(result.status_code, 422)
        self.assertNotIn("test-secret", result.text)

    def test_frontend_provider_and_key_are_used_without_persisting_connection(self):
        class Provider:
            provider_kind = "custom"
            capabilities = ModelCapabilities()

            async def chat(self, *_, **__):
                return LLMResponse(content="A valid explanation", model="frontend-model")

        with patch("main.create_llm_provider", return_value=Provider()) as factory:
            result = self.client.post("/api/v1/reasoning/runs", json={
                "question": "Explain a concept", "strategy": "direct",
                "connection": {"provider": "custom", "model": "frontend-model", "api_key": "frontend-test-secret"},
            })
        self.assertEqual(result.status_code, 200)
        selected = factory.call_args.kwargs["connection"]
        self.assertEqual(selected.api_key.get_secret_value(), "frontend-test-secret")
        self.assertEqual(result.json()["model"], "frontend-model")
        self.assertNotIn("frontend-test-secret", result.text)
        stored = self.client.get("/api/v1/reasoning/runs/" + result.json()["id"])
        self.assertNotIn("frontend-test-secret", stored.text)


if __name__ == "__main__":
    unittest.main()
