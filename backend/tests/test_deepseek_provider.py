import json
import os
import sys
import unittest

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm.deepseek_provider import DeepSeekError, DeepSeekProvider


class DeepSeekProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_structured_thinking_request_and_response(self):
        captured = {}

        def handler(request: httpx.Request):
            captured.update(json.loads(request.content))
            self.assertEqual(request.headers["Authorization"], "Bearer test-key")
            return httpx.Response(200, json={
                "model": "deepseek-test",
                "choices": [{"message": {
                    "content": '{"answer":"ok","steps":[]}',
                    "reasoning_content": "private",
                }}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7},
            })

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = DeepSeekProvider(api_key="test-key", client=client)
            response = await provider.chat(
                [{"role": "user", "content": "test"}],
                thinking=True,
                json_output=True,
            )

        self.assertEqual(captured["thinking"], {"type": "enabled"})
        self.assertEqual(captured["reasoning_effort"], "high")
        self.assertEqual(captured["response_format"], {"type": "json_object"})
        self.assertEqual(response.reasoning_content, "private")
        self.assertEqual(response.usage["total_tokens"], 7)

    async def test_missing_key_and_http_error_are_controlled(self):
        with self.assertRaises(DeepSeekError):
            await DeepSeekProvider(api_key="").chat([{"role": "user", "content": "test"}])

        def handler(request: httpx.Request):
            return httpx.Response(429, text="rate limited")

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = DeepSeekProvider(api_key="test-key", client=client)
            with self.assertRaisesRegex(DeepSeekError, "HTTP 429"):
                await provider.chat([{"role": "user", "content": "test"}])


if __name__ == "__main__":
    unittest.main()
