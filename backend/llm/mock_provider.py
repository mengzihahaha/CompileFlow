import json

from courses import list_questions
from llm.base import LLMProvider, LLMResponse
from llm.models import ModelCapabilities
from llm.providers import text_content


class MockProvider(LLMProvider):
    provider_kind = "mock"
    model = "reasoningflow-mock"
    capabilities = ModelCapabilities(thinking=True, structured_output="json_object", streaming=False)

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        thinking: bool = False,
        json_output: bool = False,
    ) -> LLMResponse:
        user_content = text_content(messages[-1]["content"]) if messages else ""
        question = next(
            (item for item in list_questions() if item.prompt in user_content),
            None,
        )
        answer = question.reference_answer if question else (
            "这是 Mock Provider 的离线演示回答。请在“模型设置”选择真实服务商与模型后进行实际学习。"
        )
        if json_output:
            citation_ids = []
            for marker in (
                "cite-dep-03",
                "cite-pipe-03",
                "cite-riscv-01",
                "cite-rvv-01",
                "cite-ast-01",
                "cite-lex-01",
            ):
                if marker in user_content:
                    citation_ids.append(marker)
                    break
            content = json.dumps({
                "answer": answer,
                "steps": [
                    {
                        "kind": "interpret",
                        "title": "识别问题目标",
                        "explanation": "提取题目中的对象、条件和需要判断的结论。",
                        "status": "valid",
                        "citation_ids": [],
                    },
                    {
                        "kind": "recall_rule",
                        "title": "应用课程规则",
                        "explanation": "根据课程中的相关定义和规则检查题目条件。",
                        "status": "valid",
                        "citation_ids": citation_ids,
                    },
                    {
                        "kind": "conclude",
                        "title": "形成结论",
                        "explanation": answer,
                        "status": "valid",
                        "citation_ids": [],
                    },
                ],
            }, ensure_ascii=False)
        else:
            content = answer
        return LLMResponse(
            content=content,
            reasoning_content="mock" if thinking else None,
            model="reasoningflow-mock",
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        )
