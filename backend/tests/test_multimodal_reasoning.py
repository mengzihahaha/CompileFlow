import os
import sys
import unittest
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm.base import LLMResponse
from llm.errors import LLMError
from llm.models import ModelCapabilities
from materials.extract import prepare_material
from materials.models import MaterialPage, StudyAttachment
from reasoning.models import RunRequest
from reasoning.orchestrator import ReasoningOrchestrator
from tests.test_materials import make_image


class FakeModel:
    provider_kind = "custom"

    def __init__(self, image=False, text="A projection explanation"):
        self.capabilities = ModelCapabilities(image_input=image)
        self.calls = []
        self.text = text

    async def chat(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return LLMResponse(content=self.text, model="test-model", usage={"total_tokens": 5})


class MultimodalTests(unittest.IsolatedAsyncioTestCase):
    async def test_attachment_rag_uses_attachment_scope_and_filters_unknown_citation(self):
        from unittest.mock import patch

        model = FakeModel(text=json.dumps({
            "answer": "Projection", "steps": [
                {"kind": "derive", "title": "Read notes", "explanation": "Projection",
                 "citation_ids": ["cite-notes-1", "cite-unrelated-course"]},
                {"kind": "conclude", "title": "Conclude", "explanation": "Projection"},
            ],
        }))
        material = StudyAttachment(id="notes", name="PCA.pdf", media_type="application/pdf", page_count=1,
                                   pages=[MaterialPage(number=1, text="Orthogonal projection")])
        with patch("reasoning.orchestrator.retrieve") as retrieve:
            run = await ReasoningOrchestrator(model).run(RunRequest(
                question="Explain projection", strategy="rag_structured", attachments=[material],
            ))
        retrieve.assert_not_called()
        self.assertEqual(run.steps[0].citation_ids, ["cite-notes-1"])
        self.assertEqual([cite.source for cite in run.citations], ["PCA.pdf"])

    async def test_prompt_only_json_repair_is_bounded_and_counted(self):
        class RepairModel(FakeModel):
            async def chat(self, messages, **kwargs):
                self.calls.append(messages)
                content = "Here is a malformed answer" if len(self.calls) == 1 else json.dumps({
                    "answer": "Answer", "steps": [
                        {"kind": "derive", "title": "Derive", "explanation": "Reason"},
                        {"kind": "conclude", "title": "Conclude", "explanation": "Answer"},
                    ],
                })
                return LLMResponse(content=content, model="prompt-only", usage={"total_tokens": 5})

        model = RepairModel()
        run = await ReasoningOrchestrator(model).run(RunRequest(question="Explain a concept", thinking=False))
        self.assertEqual(len(model.calls), 2)
        self.assertEqual(run.usage.total_tokens, 10)
        self.assertEqual(run.model_calls[-1].role, "format_repair")

    async def test_truncated_response_is_not_a_completed_run(self):
        class TruncatedModel(FakeModel):
            async def chat(self, *_, **__):
                return LLMResponse(content="unfinished", finish_reason="length")

        with self.assertRaises(LLMError) as caught:
            await ReasoningOrchestrator(TruncatedModel()).run(RunRequest(question="Explain this", strategy="direct"))
        self.assertEqual(caught.exception.code, "truncated_output")

    async def test_text_pdf_evidence_is_available_to_text_model(self):
        model = FakeModel()
        material = StudyAttachment(id="notes", name="PCA.pdf", media_type="application/pdf", page_count=1,
                                   pages=[MaterialPage(number=1, text="Projection and covariance")])
        run = await ReasoningOrchestrator(model).run(RunRequest(
            question="Explain projection", strategy="direct", attachments=[material],
        ))
        self.assertIn("Projection and covariance", model.calls[0][0][1]["content"])
        self.assertEqual(run.citations[0].origin, "attachment_text")
        self.assertEqual(run.attachments[0].processing, "文字提取")

    async def test_vision_model_receives_image_parts(self):
        model = FakeModel(image=True)
        material = prepare_material("formula.png", make_image())
        run = await ReasoningOrchestrator(model).run(RunRequest(
            question="Explain formula", strategy="direct", attachments=[material],
        ))
        content = model.calls[0][0][1]["content"]
        self.assertTrue(any(part["type"] == "image_url" for part in content))
        self.assertEqual(run.citations[0].origin, "attachment_image")
        self.assertNotIn("base64", run.model_dump_json())

    async def test_text_model_without_reader_does_not_silently_drop_image(self):
        model = FakeModel()
        material = prepare_material("formula.png", make_image())
        with self.assertRaises(LLMError) as caught:
            await ReasoningOrchestrator(model).run(RunRequest(question="Read this", strategy="direct", attachments=[material]))
        self.assertEqual(caught.exception.code, "unsupported_image")
        self.assertEqual(model.calls, [])

    async def test_separate_reader_is_used_and_usage_is_included(self):
        from unittest.mock import patch

        model = FakeModel()
        reader = FakeModel(image=True, text="x squared plus y squared")
        material = prepare_material("formula.png", make_image())
        with patch("reasoning.orchestrator.create_llm_provider", return_value=reader):
            run = await ReasoningOrchestrator(model).run(RunRequest(
                question="Explain formula", strategy="direct", attachments=[material],
                vision_connection={"provider": "custom", "model": "reader"},
            ))
        self.assertIn(reader.text, model.calls[0][0][1]["content"])
        self.assertIsInstance(model.calls[0][0][1]["content"], str)
        self.assertEqual(run.usage.total_tokens, 10)
        self.assertEqual([call.role for call in run.model_calls], ["recognition", "teaching"])
        self.assertEqual(run.citations[0].origin, "attachment_recognition")

    async def test_long_attachment_retrieves_relevant_pages_only(self):
        from materials.context import prepare_context

        pages = [
            MaterialPage(number=1, text="泊松过程的定义与性质：泊松过程是到达间隔服从指数分布的计数过程。"),
            MaterialPage(number=2, text="泊松过程的期望与方差推导。"),
        ]
        for number in range(3, 15):
            pages.append(MaterialPage(number=number, text=f"第 {number} 页：编译原理的词法分析、语法树与数据依赖内容。"))
        material = StudyAttachment(id="notes", name="随机过程.pdf", media_type="application/pdf",
                                   page_count=len(pages), pages=pages)
        context = await prepare_context([material], FakeModel(), None, question="泊松过程的到达间隔服从什么分布")
        self.assertEqual([cite.page for cite in context.citations], [1, 2])
        self.assertIn("泊松过程", context.text)
        self.assertNotIn("编译原理", context.text)

    async def test_short_attachment_keeps_all_text(self):
        from materials.context import prepare_context

        pages = [
            MaterialPage(number=1, text="关于泊松过程的说明。"),
            MaterialPage(number=2, text="关于编译原理的说明。"),
        ]
        material = StudyAttachment(id="notes", name="notes.pdf", media_type="application/pdf",
                                   page_count=2, pages=pages)
        context = await prepare_context([material], FakeModel(), None, question="泊松过程")
        self.assertEqual(len(context.citations), 2)

    def test_attachments_cannot_reuse_fixed_question_grading(self):
        with self.assertRaises(ValueError):
            RunRequest(question="Explain formula", question_id="dep-002", attachments=[prepare_material("n.txt", b"notes")])


if __name__ == "__main__":
    unittest.main()
