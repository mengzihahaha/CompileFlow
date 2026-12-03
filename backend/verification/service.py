import math
import re
from collections.abc import Iterable
from typing import Any

from .models import StepDiagnosis, VerificationResult


_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+|[\u3400-\u4dbf\u4e00-\u9fff]")
_NUMBER_RE = re.compile(
    r"(?<![\w.])[+-]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][+-]?\d+)?(?!\w)"
)


def _normalize_text(value: Any) -> str:
    return " ".join(str(value).casefold().split())


def _contains_term(text: str, term: str) -> bool:
    normalized_text = _normalize_text(text)
    normalized_term = _normalize_text(term)
    if normalized_term.isascii() and re.fullmatch(r"[a-z0-9_]+", normalized_term):
        pattern = rf"(?<![a-z0-9_]){re.escape(normalized_term)}(?![a-z0-9_])"
    else:
        pattern = re.escape(normalized_term)
    for match in re.finditer(pattern, normalized_text, flags=re.IGNORECASE):
        prefix = normalized_text[max(0, match.start() - 8):match.start()]
        if not re.search(r"(?:不存在|不是|并非|不等于|没有|\bnot\b|\bno\b|\bwithout\b)\s*$", prefix):
            return True
    return False


def _result(status: str, method: str, explanation: str, step_ids: Iterable[str]):
    return VerificationResult(
        status=status,
        method=method,
        explanation=explanation,
        affected_step_ids=tuple(step_ids),
    )


def validate_answer(
    question: Any,
    answer: str,
    step_ids: Iterable[str] = (),
    *,
    reveal_expected: bool = False,
) -> VerificationResult:
    """Validate an answer against a Question-like object's public attributes."""
    answer_text = str(answer).strip()
    affected = tuple(step_ids)
    validator = getattr(question, "validator", None)

    if validator is not None:
        kind = validator.kind
        if kind == "exact":
            expected = tuple(str(value) for value in validator.expected)
            passed = _normalize_text(answer_text) in {
                _normalize_text(value) for value in expected
            }
            return _result(
                "pass" if passed else "fail",
                kind,
                "答案与一个预期值完全匹配。" if passed else "答案与预期值不完全匹配。",
                affected,
            )

        if kind == "contains_all":
            missing = [
                str(value)
                for value in validator.expected
                if not _contains_term(answer_text, str(value))
            ]
            passed = not missing
            explanation = (
                "答案包含全部必需内容。"
                if passed
                else (
                    f"答案缺少必需内容：{', '.join(missing)}。"
                    if reveal_expected
                    else "答案缺少必要概念，或使用否定表述否认了必要条件。"
                )
            )
            return _result("pass" if passed else "fail", kind, explanation, affected)

        if kind == "numeric_range":
            values = []
            for match in _NUMBER_RE.finditer(answer_text):
                prefix = answer_text[max(0, match.start() - 8):match.start()].casefold()
                if re.search(r"(?:不是|并非|不等于|\bnot\b)\s*$", prefix):
                    continue
                value = float(match.group(0))
                if math.isfinite(value):
                    values.append(value)
            passed = any(validator.minimum <= value <= validator.maximum for value in values)
            explanation = (
                f"答案包含范围 [{validator.minimum}, {validator.maximum}] 内的数值。"
                if passed
                else (
                    f"答案未包含范围 [{validator.minimum}, {validator.maximum}] 内的数值。"
                    if reveal_expected
                    else "答案中的有效数值不满足题目要求。"
                )
            )
            return _result("pass" if passed else "fail", kind, explanation, affected)

        raise ValueError(f"unsupported validator kind: {kind}")

    reference = str(getattr(question, "reference_answer", ""))
    reference_tokens = set(_TOKEN_RE.findall(reference.casefold()))
    answer_tokens = set(_TOKEN_RE.findall(answer_text.casefold()))
    if not reference_tokens:
        return _result("unknown", "token_coverage", "参考答案没有可比较的 token。", affected)

    coverage = len(reference_tokens & answer_tokens) / len(reference_tokens)
    if _normalize_text(reference) == _normalize_text(answer_text):
        status = "pass"
    elif not answer_tokens:
        status = "fail"
    else:
        status = "unknown"
    return _result(
        status,
        "token_coverage",
        f"答案覆盖参考答案 token 的 {coverage:.0%}；保守判定为 {status}。",
        affected,
    )


def diagnose_steps(steps: Iterable[Any], verification: VerificationResult) -> StepDiagnosis:
    """Locate the most useful public reasoning step to revise."""
    step_list = list(steps)
    uncertain = next(
        (step for step in step_list if getattr(step, "status", None) == "uncertain"),
        None,
    )
    if uncertain is not None:
        step_id = str(getattr(uncertain, "id"))
        return StepDiagnosis(
            category="uncertain_step",
            explanation=f"步骤 {step_id} 被标记为 uncertain，是最早需要复核的位置。",
            correction="补充依据或重新推导该步骤，再检查后续结论。",
            affected_step_ids=(step_id,),
        )

    if verification.status == "fail":
        conclusion = next(
            (
                step
                for step in reversed(step_list)
                if getattr(step, "kind", None) == "conclude"
            ),
            None,
        )
        affected = (
            (str(getattr(conclusion, "id")),)
            if conclusion is not None
            else verification.affected_step_ids
        )
        return StepDiagnosis(
            category="incorrect_conclusion",
            explanation="答案验证失败，应优先修正最终结论。",
            correction="依据验证反馈重新形成结论。",
            affected_step_ids=affected,
        )

    if verification.status == "unknown":
        return StepDiagnosis(
            category="verification_unknown",
            explanation="现有答案与参考信息不足以可靠判断正误。",
            correction="补充关键术语、计算结果或可核验依据。",
            affected_step_ids=verification.affected_step_ids,
        )

    return StepDiagnosis(
        category="none",
        explanation="未发现需要修正的步骤。",
        correction=None,
        affected_step_ids=(),
    )
