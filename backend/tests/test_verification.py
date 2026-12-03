import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from courses.models import ValidatorSpec
from verification import diagnose_steps, validate_answer


def question(reference_answer="", validator=None):
    return SimpleNamespace(reference_answer=reference_answer, validator=validator)


class VerificationTests(unittest.TestCase):
    def test_exact_validator_accepts_normalized_alternative(self):
        result = validate_answer(
            question(validator=ValidatorSpec(kind="exact", expected=("ADD A0, A1",))),
            "  add a0, a1  ",
            ("step-2",),
        )

        self.assertEqual(result.status, "pass")
        self.assertEqual(result.method, "exact")
        self.assertEqual(result.affected_step_ids, ("step-2",))

    def test_exact_validator_rejects_different_answer(self):
        result = validate_answer(
            question(validator=ValidatorSpec(kind="exact", expected=("yes", "是"))),
            "no",
        )
        self.assertEqual(result.status, "fail")

    def test_contains_all_validator_is_case_insensitive(self):
        result = validate_answer(
            question(validator=ValidatorSpec(
                kind="contains_all", expected=("RAW", "距离", "1")
            )),
            "存在 raw 依赖，距离为 1。",
        )
        self.assertEqual(result.status, "pass")

    def test_contains_all_validator_reports_failure(self):
        result = validate_answer(
            question(validator=ValidatorSpec(
                kind="contains_all", expected=("ta", "ma", "tu", "mu")
            )),
            "ta and ma",
        )
        self.assertEqual(result.status, "fail")
        self.assertNotIn("tu", result.explanation)

    def test_contains_all_rejects_negated_and_partial_terms(self):
        validator = ValidatorSpec(kind="contains_all", expected=("RAW", "1"))
        self.assertEqual(
            validate_answer(question(validator=validator), "不存在 RAW，距离不是 1").status,
            "fail",
        )
        self.assertEqual(
            validate_answer(question(validator=validator), "存在 DRAW，距离为 10").status,
            "fail",
        )

    def test_numeric_range_accepts_any_number_in_range(self):
        result = validate_answer(
            question(validator=ValidatorSpec(
                kind="numeric_range", minimum=1.04, maximum=1.04
            )),
            "CPI changes from 1.40 to 1.04.",
        )
        self.assertEqual(result.status, "pass")

    def test_numeric_range_rejects_missing_or_out_of_range_number(self):
        validator = ValidatorSpec(kind="numeric_range", minimum=4, maximum=4)
        self.assertEqual(
            validate_answer(question(validator=validator), "three cycles").status,
            "fail",
        )
        self.assertEqual(
            validate_answer(question(validator=validator), "5 cycles").status,
            "fail",
        )
        self.assertEqual(
            validate_answer(question(validator=validator), "答案不是 4，而是 5").status,
            "fail",
        )

    def test_reference_token_coverage_has_conservative_outcomes(self):
        item = question(reference_answer="RAW dependency 距离 one")

        self.assertEqual(
            validate_answer(item, "raw dependency 距离 one").status,
            "pass",
        )
        self.assertEqual(validate_answer(item, "RAW only").status, "unknown")
        self.assertEqual(validate_answer(item, "unrelated answer").status, "unknown")

    def test_empty_reference_is_unknown(self):
        self.assertEqual(validate_answer(question(), "answer").status, "unknown")

    def test_diagnosis_prefers_first_uncertain_step(self):
        steps = [
            SimpleNamespace(id="s1", kind="derive", status="uncertain"),
            SimpleNamespace(id="s2", kind="conclude", status="uncertain"),
        ]
        verification = validate_answer(
            question(validator=ValidatorSpec(kind="exact", expected=("yes",))),
            "no",
        )

        diagnosis = diagnose_steps(steps, verification)

        self.assertEqual(diagnosis.category, "uncertain_step")
        self.assertEqual(diagnosis.affected_step_ids, ("s1",))

    def test_failed_verification_uses_last_conclusion(self):
        steps = [
            SimpleNamespace(id="s1", kind="conclude", status="valid"),
            SimpleNamespace(id="s2", kind="derive", status="valid"),
            SimpleNamespace(id="s3", kind="conclude", status="valid"),
        ]
        verification = validate_answer(
            question(validator=ValidatorSpec(kind="exact", expected=("yes",))),
            "no",
        )

        diagnosis = diagnose_steps(steps, verification)

        self.assertEqual(diagnosis.category, "incorrect_conclusion")
        self.assertEqual(diagnosis.affected_step_ids, ("s3",))

    def test_unknown_and_pass_diagnoses_are_json_serializable(self):
        unknown = validate_answer(question(reference_answer="a b c d"), "a b")
        unknown_diagnosis = diagnose_steps([], unknown)
        passed = validate_answer(question(reference_answer="a b"), "a b")
        pass_diagnosis = diagnose_steps([], passed)

        self.assertEqual(unknown_diagnosis.category, "verification_unknown")
        self.assertEqual(pass_diagnosis.category, "none")
        self.assertEqual(unknown_diagnosis.model_dump(mode="json")["affected_step_ids"], [])
        self.assertEqual(pass_diagnosis.model_dump(mode="json")["correction"], None)


if __name__ == "__main__":
    unittest.main()
