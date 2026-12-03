from pydantic import BaseModel, Field, model_validator

from reasoning.models import StrategyKind


class EvaluationRequest(BaseModel):
    run_ids: list[str] = Field(min_length=2, max_length=30)

    @model_validator(mode="after")
    def unique_run_ids(self) -> "EvaluationRequest":
        if len(set(self.run_ids)) != len(self.run_ids):
            raise ValueError("run_ids must be unique")
        return self


class StrategyMetrics(BaseModel):
    strategy: StrategyKind
    runs: int
    passed: int
    failed: int
    unknown: int
    average_score: float
    average_tokens: float
    average_latency_ms: float
    citation_coverage: float


class EvaluationReport(BaseModel):
    run_count: int
    question_count: int
    strategies: list[StrategyMetrics]
