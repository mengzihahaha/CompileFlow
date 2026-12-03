import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pydantic import ValidationError

from evaluation import EvaluationRequest, build_report
from reasoning.models import ReasoningRun, ReasoningStep, StrategyKind, Usage
from verification import VerificationResult


def make_run(run_id, strategy, status, tokens, duration, cited=False):
    return ReasoningRun(
        id=run_id,
        question="test",
        question_id="dep-002",
        strategy=strategy,
        answer="answer",
        steps=[ReasoningStep(
            id="step-1",
            sequence=1,
            kind="conclude",
            title="结论",
            explanation="说明",
            citation_ids=["cite-dep-03"] if cited else [],
        )],
        model="test",
        usage=Usage(total_tokens=tokens),
        duration_ms=duration,
        verification=VerificationResult(
            status=status,
            method="contains_all",
            explanation="test",
        ),
    )


class EvaluationTests(unittest.TestCase):
    def test_request_rejects_duplicate_run_ids(self):
        with self.assertRaises(ValidationError):
            EvaluationRequest(run_ids=["same", "same"])

    def test_report_groups_strategies(self):
        report = build_report([
            make_run("1", StrategyKind.DIRECT, "fail", 10, 100),
            make_run("2", StrategyKind.STRUCTURED, "pass", 30, 300),
            make_run("3", StrategyKind.RAG_STRUCTURED, "pass", 40, 400, cited=True),
        ])

        self.assertEqual(report.run_count, 3)
        self.assertEqual(report.question_count, 1)
        self.assertEqual(len(report.strategies), 3)
        rag = next(item for item in report.strategies if item.strategy == StrategyKind.RAG_STRUCTURED)
        self.assertEqual(rag.average_score, 1.0)
        self.assertEqual(rag.citation_coverage, 1.0)


if __name__ == "__main__":
    unittest.main()
