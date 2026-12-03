from typing import Literal

from pydantic import BaseModel, ConfigDict


class VerificationModel(BaseModel):
    model_config = ConfigDict(frozen=True)


class VerificationResult(VerificationModel):
    status: Literal["pass", "fail", "unknown"]
    method: Literal["exact", "contains_all", "numeric_range", "token_coverage"]
    explanation: str
    affected_step_ids: tuple[str, ...] = ()


class StepDiagnosis(VerificationModel):
    category: Literal[
        "uncertain_step",
        "incorrect_conclusion",
        "verification_unknown",
        "none",
    ]
    explanation: str
    correction: str | None = None
    affected_step_ids: tuple[str, ...] = ()
