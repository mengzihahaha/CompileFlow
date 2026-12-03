from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, model_validator

from llm.models import ModelConnection
from materials.models import AttachmentSummary, StudyAttachment
from retrieval.models import Citation
from verification.models import StepDiagnosis, VerificationResult


class StrategyKind(str, Enum):
    DIRECT = "direct"
    STRUCTURED = "structured"
    RAG_STRUCTURED = "rag_structured"


class RunRequest(BaseModel):
    question: str = Field(min_length=3, max_length=8000)
    question_id: str | None = None
    learner_answer: str | None = Field(default=None, max_length=8000)
    strategy: StrategyKind = StrategyKind.STRUCTURED
    thinking: bool = True
    api_key: SecretStr | None = Field(default=None, max_length=512, exclude=True, repr=False)
    connection: ModelConnection | None = Field(default=None, exclude=True, repr=False)
    vision_connection: ModelConnection | None = Field(default=None, exclude=True, repr=False)
    attachments: list[StudyAttachment] = Field(default_factory=list, max_length=5, exclude=True, repr=False)

    @model_validator(mode="after")
    def check_material_budget(self):
        if self.attachments and self.question_id:
            raise ValueError("附件学习需要使用自定义问题，不能套用原题的验证规则")
        if len({item.id for item in self.attachments}) != len(self.attachments):
            raise ValueError("附件编号不能重复")
        pages = [page for attachment in self.attachments for page in attachment.pages]
        if sum(bool(page.image_data_url) for page in pages) > 6:
            raise ValueError("每次学习最多包含 6 页图片")
        if sum(len(page.text) for page in pages) > 120_000:
            raise ValueError("材料文字过长，请减少附件")
        if sum(len(page.image_data_url or "") for page in pages) > 16_000_000:
            raise ValueError("图片总量过大，请减少附件")
        return self


class ReasoningStep(BaseModel):
    id: str
    sequence: int = Field(ge=1)
    kind: Literal[
        "interpret",
        "recall_rule",
        "derive",
        "calculate",
        "verify",
        "conclude",
    ]
    title: str
    explanation: str
    status: Literal["valid", "uncertain"] = "valid"
    citation_ids: list[str] = Field(default_factory=list)


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ModelCall(BaseModel):
    role: Literal["teaching", "recognition", "format_repair"]
    provider: str
    model: str
    usage: Usage
    material: str | None = None


class ReasoningRun(BaseModel):
    id: str
    status: Literal["completed"] = "completed"
    question: str
    question_id: str | None = None
    strategy: StrategyKind
    answer: str
    steps: list[ReasoningStep]
    model: str
    usage: Usage
    duration_ms: int
    has_private_reasoning: bool = False
    citations: list[Citation] = Field(default_factory=list)
    verification: VerificationResult | None = None
    diagnosis: StepDiagnosis | None = None
    learner_verification: VerificationResult | None = None
    learner_diagnosis: StepDiagnosis | None = None
    provider: str | None = None
    model_calls: list[ModelCall] = Field(default_factory=list)
    attachments: list[AttachmentSummary] = Field(default_factory=list)
    notices: list[str] = Field(default_factory=list)
