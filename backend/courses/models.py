from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


QuestionKind = Literal["multiple_choice", "short_answer", "analysis", "coding"]
Difficulty = Literal["beginner", "intermediate", "advanced"]
# 模块 ID 放宽为任意短横线字符串，以支持新增课程与模块。
ModuleId = str


class CatalogModel(BaseModel):
    model_config = ConfigDict(frozen=True)


class CourseModule(CatalogModel):
    id: str = Field(pattern=r"^[a-z0-9_-]+$")
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    # 该模块参与 RAG 检索时使用的语料主题（retrieval 里的 source_id）。
    source_ids: tuple[str, ...] = Field(default_factory=tuple)


class Course(CatalogModel):
    id: str = Field(pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    modules: tuple[CourseModule, ...] = Field(min_length=1)
    question_count: int = Field(default=0, ge=0)


class RubricItem(CatalogModel):
    criterion: str = Field(min_length=1)
    points: int = Field(gt=0)


class ValidatorSpec(CatalogModel):
    kind: Literal["exact", "contains_all", "numeric_range"]
    expected: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None

    @model_validator(mode="after")
    def check_configuration(self) -> "ValidatorSpec":
        if self.kind in {"exact", "contains_all"} and not self.expected:
            raise ValueError("text validators require expected values")
        if self.kind == "numeric_range" and (
            self.minimum is None or self.maximum is None or self.minimum > self.maximum
        ):
            raise ValueError("numeric_range requires an ordered minimum and maximum")
        return self


class Question(CatalogModel):
    id: str = Field(pattern=r"^[a-z0-9-]+$")
    module: str = Field(pattern=r"^[a-z0-9_-]+$")
    title: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    kind: QuestionKind
    difficulty: Difficulty
    knowledge_tags: tuple[str, ...] = Field(min_length=1)
    reference_answer: str = Field(min_length=1)
    rubric: tuple[RubricItem, ...] = Field(min_length=1)
    hints: tuple[str, str, str]
    source_ids: tuple[str, ...] = Field(min_length=1)
    validator: ValidatorSpec | None = None

    @model_validator(mode="after")
    def check_rubric(self) -> "Question":
        if sum(item.points for item in self.rubric) != 10:
            raise ValueError("rubric points must total 10")
        return self


class QuestionSummary(CatalogModel):
    id: str
    module: str
    title: str
    prompt: str
    kind: QuestionKind
    difficulty: Difficulty
    knowledge_tags: tuple[str, ...]
