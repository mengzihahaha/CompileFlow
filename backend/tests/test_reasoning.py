import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm.base import LLMProvider, LLMResponse
from reasoning.models import RunRequest, StrategyKind
from reasoning.orchestrator import ReasoningOrchestrator, ReasoningOutputError


class FakeProvider(LLMProvider):
    def __init__(self, response: LLMResponse):
        self.response = response
        self.calls = []

    async def chat(self, messages, *, thinking=False, json_output=False):
        self.calls.append({
            "messages": messages,
            "thinking": thinking,
            "json_output": json_output,
        })
        return self.response


class ReasoningOrchestratorTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_strategy_creates_single_conclusion(self):
        provider = FakeProvider(LLMResponse(
            content="该循环存在跨迭代依赖。",
            model="deepseek-test",
            usage={"total_tokens": 20},
        ))

        run = await ReasoningOrchestrator(provider).run(RunRequest(
            question="这个循环可以并行吗？",
            strategy=StrategyKind.DIRECT,
        ))

        self.assertEqual(run.answer, "该循环存在跨迭代依赖。")
        self.assertEqual(len(run.steps), 1)
        self.assertEqual(run.steps[0].kind, "conclude")
        self.assertFalse(provider.calls[0]["thinking"])
        self.assertFalse(provider.calls[0]["json_output"])

    async def test_structured_strategy_parses_steps_and_usage(self):
        payload = {
            "answer": "不能直接并行化。",
            "steps": [
                {
                    "kind": "interpret",
                    "title": "识别访问",
                    "explanation": "读取 a[i-1] 并写入 a[i]。",
                    "status": "valid",
                },
                {
                    "kind": "conclude",
                    "title": "得出结论",
                    "explanation": "循环存在跨迭代依赖。",
                    "status": "valid",
                },
            ],
        }
        provider = FakeProvider(LLMResponse(
            content=json.dumps(payload, ensure_ascii=False),
            reasoning_content="private reasoning",
            model="deepseek-test",
            usage={"prompt_tokens": 12, "completion_tokens": 18, "total_tokens": 30},
        ))

        run = await ReasoningOrchestrator(provider).run(RunRequest(
            question="这个循环可以并行吗？",
            strategy=StrategyKind.STRUCTURED,
            thinking=True,
        ))

        self.assertEqual(len(run.steps), 2)
        self.assertEqual(run.steps[1].kind, "conclude")
        self.assertEqual(run.usage.total_tokens, 30)
        self.assertTrue(run.has_private_reasoning)
        self.assertTrue(provider.calls[0]["thinking"])
        self.assertTrue(provider.calls[0]["json_output"])

    async def test_structured_strategy_rejects_invalid_json(self):
        provider = FakeProvider(LLMResponse(content="not-json"))

        with self.assertRaises(ReasoningOutputError):
            await ReasoningOrchestrator(provider).run(RunRequest(
                question="解释数据依赖",
                strategy=StrategyKind.STRUCTURED,
            ))

    def test_structured_parser_rejects_wrong_shapes(self):
        with self.assertRaises(ReasoningOutputError):
            ReasoningOrchestrator._parse_structured("[]")
        with self.assertRaises(ReasoningOutputError):
            ReasoningOrchestrator._parse_structured(json.dumps({
                "answer": "answer",
                "steps": [{
                    "kind": "derive",
                    "title": "only",
                    "explanation": "missing conclusion",
                    "citation_ids": None,
                }],
            }))

    async def test_rag_strategy_injects_and_filters_citations(self):
        payload = {
            "answer": "距离非零的真依赖限制循环并行化。",
            "steps": [
                {
                    "kind": "recall_rule",
                    "title": "依赖距离规则",
                    "explanation": "距离非零会约束迭代顺序。",
                    "status": "valid",
                    "citation_ids": ["cite-dep-03", "cite-made-up"],
                },
                {
                    "kind": "conclude",
                    "title": "结论",
                    "explanation": "不能直接并行。",
                    "status": "valid",
                    "citation_ids": [],
                },
            ],
        }
        provider = FakeProvider(LLMResponse(
            content=json.dumps(payload, ensure_ascii=False),
            model="deepseek-test",
        ))

        run = await ReasoningOrchestrator(provider).run(RunRequest(
            question="循环携带依赖距离为什么限制并行化？",
            strategy=StrategyKind.RAG_STRUCTURED,
        ))

        self.assertGreater(len(run.citations), 0)
        self.assertEqual(run.steps[0].citation_ids, ["cite-dep-03"])
        self.assertIn("可用参考资料", provider.calls[0]["messages"][1]["content"])


if __name__ == "__main__":
    unittest.main()
