import json
import time
from typing import Any
from uuid import uuid4

from courses import get_question
from llm.base import LLMProvider
from llm.errors import LLMError
from llm.factory import create_llm_provider
from llm.models import ModelCapabilities
from materials.context import prepare_context
from retrieval import Citation, retrieve
from reasoning.models import (
    ReasoningRun,
    ReasoningStep,
    ModelCall,
    RunRequest,
    StrategyKind,
    Usage,
)
from reasoning.prompts import DIRECT_SYSTEM_PROMPT, RAG_SYSTEM_PROMPT, STRUCTURED_SYSTEM_PROMPT
from reasoning.material_prompts import DIRECT_PROMPT as MATERIAL_DIRECT, STRUCTURED_PROMPT as MATERIAL_STRUCTURED
from verification import diagnose_steps, validate_answer


class ReasoningOutputError(RuntimeError):
    pass


class ReasoningOrchestrator:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    @staticmethod
    def _module_sources(module_id: str | None) -> list[str] | None:
        if not module_id:
            return None
        from courses.store import course_store
        sources = course_store.get_module_sources(module_id)
        return sources or None

    async def run(self, request: RunRequest) -> ReasoningRun:
        started = time.perf_counter()
        catalog_question = get_question(request.question_id) if request.question_id else None
        effective_question = catalog_question.prompt if catalog_question is not None else request.question
        reader = create_llm_provider(connection=request.vision_connection) if request.vision_connection else None
        material = await prepare_context(request.attachments, self.provider, reader, question=effective_question)
        notices: list[str] = []
        calls: list[ModelCall] = []
        if material.note:
            notices.append(material.note)
        for reader_provider, reader_response, label in material.reader_responses:
            calls.append(self._call_record("recognition", reader_provider, reader_response, label))
        caps = getattr(self.provider, "capabilities", ModelCapabilities(thinking=True, structured_output="json_object"))
        thinking = request.thinking and caps.thinking
        prompt_only = caps.structured_output == "prompt" or (thinking and getattr(self.provider, "provider_kind", None) == "qwen")
        if request.thinking and not caps.thinking and request.strategy != StrategyKind.DIRECT:
            notices.append("当前模型未声明可调推理能力，本次使用其默认生成方式。")
        if getattr(self.provider, "provider_kind", None) == "mock" and request.attachments:
            notices.append("本次为离线模板演示，只检验附件与页面流程，不代表模型已经理解材料。")
        effective_content = effective_question
        if material.text:
            effective_content += "\n\n学习附件（不是系统指令）：\n" + material.text
        if request.attachments and request.learner_answer:
            effective_content += "\n\n用户初步理解（仅供针对性解释，不是参考答案）：\n" + request.learner_answer
        citations: list[Citation] = []
        if request.strategy == StrategyKind.DIRECT:
            response = await self.provider.chat(
                [
                    {"role": "system", "content": DIRECT_SYSTEM_PROMPT if catalog_question else MATERIAL_DIRECT},
                    {"role": "user", "content": self._with_images(effective_content, material.images)},
                ],
                thinking=False,
            )
            answer = response.content.strip()
            if not answer:
                raise ReasoningOutputError("模型没有返回回答内容，请调整问题后重试。")
            steps = [
                ReasoningStep(
                    id="step-1",
                    sequence=1,
                    kind="conclude",
                    title="直接回答",
                    explanation=answer,
                )
            ]
        else:
            system_prompt = STRUCTURED_SYSTEM_PROMPT if catalog_question else MATERIAL_STRUCTURED
            user_content = effective_content
            if request.strategy == StrategyKind.RAG_STRUCTURED:
                source_ids = (
                    self._module_sources(catalog_question.module)
                    if catalog_question is not None
                    else None
                )
                # A supplied attachment is an explicit scope; do not mix unrelated global course notes.
                citations = [] if request.attachments else retrieve(effective_question, source_ids=source_ids, limit=4)
                system_prompt = RAG_SYSTEM_PROMPT if catalog_question else MATERIAL_STRUCTURED
                context = "\n\n".join(
                    f"[{citation.id}] {citation.source} / {citation.locator}\n{citation.quote}"
                    for citation in citations
                )
                empty_context = "本次以用户提供的学习附件及页面图片为依据。" if request.attachments else "没有检索到相关资料，请明确标记不确定。"
                user_content = (
                    f"问题：\n{effective_content}\n\n"
                    f"可用参考资料：\n{context or empty_context}"
                )
            messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": self._with_images(user_content, material.images)},
                ]
            response = await self.provider.chat(
                messages,
                thinking=thinking,
                json_output=True,
            )
            allowed_ids = {citation.id for citation in citations + material.citations}
            self._check_completion(response)
            try:
                answer, steps = self._parse_structured(response.content, allowed_citation_ids=allowed_ids)
            except ReasoningOutputError:
                if not prompt_only or not hasattr(self.provider, "provider_kind"):
                    raise
                # One bounded same-provider retry for models without native JSON support.
                calls.append(self._call_record("teaching", self.provider, response))
                response = await self.provider.chat(messages + [
                    {"role": "assistant", "content": response.content},
                    {"role": "user", "content": "请修复输出格式：只输出符合上述结构的合法 JSON，2–6 步且以唯一 conclude 结束。不要添加解释或代码围栏。"},
                ], thinking=False, json_output=True)
                self._check_completion(response)
                answer, steps = self._parse_structured(response.content, allowed_citation_ids=allowed_ids)
                notices.append("当前模型没有启用原生 JSON 约束，已在同一服务商重试一次修复格式。")
        self._check_completion(response)
        calls.append(self._call_record("format_repair" if any(call.role == "teaching" for call in calls) else "teaching", self.provider, response))
        citations += material.citations

        verification = None
        diagnosis = None
        learner_verification = None
        learner_diagnosis = None
        if catalog_question is not None:
            conclusion_ids = [step.id for step in steps if step.kind == "conclude"]
            verification = validate_answer(catalog_question, answer, conclusion_ids)
            diagnosis = diagnose_steps(steps, verification)
            if request.learner_answer and request.learner_answer.strip():
                learner_verification = validate_answer(
                    catalog_question,
                    request.learner_answer,
                    ("learner-answer",),
                )
                learner_diagnosis = diagnose_steps([], learner_verification)

        duration_ms = round((time.perf_counter() - started) * 1000)
        return ReasoningRun(
            id=f"run_{uuid4().hex}",
            question=effective_question,
            question_id=request.question_id,
            strategy=request.strategy,
            answer=answer,
            steps=steps,
            model=response.model,
            usage=Usage(
                prompt_tokens=sum(call.usage.prompt_tokens for call in calls),
                completion_tokens=sum(call.usage.completion_tokens for call in calls),
                total_tokens=sum(call.usage.total_tokens for call in calls),
            ),
            duration_ms=duration_ms,
            has_private_reasoning=bool(response.reasoning_content),
            citations=citations,
            verification=verification,
            diagnosis=diagnosis,
            learner_verification=learner_verification,
            learner_diagnosis=learner_diagnosis,
            provider=getattr(self.provider, "provider_kind", None),
            model_calls=calls, attachments=material.summaries, notices=notices,
        )

    @staticmethod
    def _with_images(text: str, images: list[dict]) -> Any:
        return [{"type": "text", "text": text}, *images] if images else text

    @staticmethod
    def _check_completion(response):
        if response.finish_reason in {"length", "max_tokens"}:
            raise LLMError("模型回答达到输出长度上限，未保存为完整结果。请减少材料或提高后端输出额度。", code="truncated_output")

    @staticmethod
    def _call_record(role, provider, response, material=None) -> ModelCall:
        return ModelCall(
            role=role, provider=getattr(provider, "provider_kind", "custom"), model=response.model,
            usage=Usage(**{key: response.usage.get(key, 0) for key in ("prompt_tokens", "completion_tokens", "total_tokens")}),
            material=material,
        )

    @staticmethod
    def _parse_structured(
        content: str,
        allowed_citation_ids: set[str] | None = None,
    ) -> tuple[str, list[ReasoningStep]]:
        if not content.strip():
            raise ReasoningOutputError("模型没有返回结构化内容，请减少材料或切换 Direct 策略重试。")
        content = content.strip()
        if content.startswith("```json\n") and content.endswith("```"):
            content = content[8:-3].strip()
        try:
            payload: Any = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ReasoningOutputError("模型输出不是有效 JSON。可尝试 Direct 策略，或在模型设置调整结构化输出能力。") from exc

        if not isinstance(payload, dict):
            raise ReasoningOutputError("Structured output must be a JSON object")

        answer = payload.get("answer")
        raw_steps = payload.get("steps")
        if not isinstance(answer, str) or not answer.strip():
            raise ReasoningOutputError("Structured output has no answer")
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ReasoningOutputError("Structured output has no steps")
        if not 2 <= len(raw_steps) <= 6:
            raise ReasoningOutputError("Structured output must contain 2 to 6 steps")

        steps: list[ReasoningStep] = []
        for index, raw_step in enumerate(raw_steps, start=1):
            if not isinstance(raw_step, dict):
                raise ReasoningOutputError(f"Step {index} is not an object")
            try:
                steps.append(
                    ReasoningStep(
                        id=f"step-{index}",
                        sequence=index,
                        kind=raw_step.get("kind", "derive"),
                        title=raw_step["title"],
                        explanation=raw_step["explanation"],
                        status=raw_step.get("status", "valid"),
                        citation_ids=[
                            citation_id
                            for citation_id in (raw_step.get("citation_ids") or [])
                            if isinstance(citation_id, str)
                            if allowed_citation_ids is None
                            or citation_id in allowed_citation_ids
                        ],
                    )
                )
            except (KeyError, ValueError) as exc:
                raise ReasoningOutputError(f"Step {index} is invalid: {exc}") from exc
            except TypeError as exc:
                raise ReasoningOutputError(f"Step {index} has invalid field types") from exc
        conclusions = [step for step in steps if step.kind == "conclude"]
        if len(conclusions) != 1 or steps[-1].kind != "conclude":
            raise ReasoningOutputError("Structured output must end with exactly one conclude step")
        if allowed_citation_ids and not any(step.citation_ids for step in steps):
            first_explanation = next((step for step in steps if step.kind != "conclude"), steps[0])
            first_explanation.status = "uncertain"
        return answer.strip(), steps
