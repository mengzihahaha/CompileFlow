import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reasoning.models import ReasoningRun, ReasoningStep, StrategyKind, Usage
from reasoning.store import RunStore


def make_run(run_id: str) -> ReasoningRun:
    return ReasoningRun(
        id=run_id,
        question="question",
        strategy=StrategyKind.DIRECT,
        answer="answer",
        steps=[ReasoningStep(
            id="step-1",
            sequence=1,
            kind="conclude",
            title="answer",
            explanation="answer",
        )],
        model="mock",
        usage=Usage(),
        duration_ms=1,
    )


class RunStoreTests(unittest.TestCase):
    def test_evicts_oldest_and_lists_newest_first(self):
        store = RunStore(max_runs=2)
        store.add(make_run("one"))
        store.add(make_run("two"))
        store.add(make_run("three"))

        self.assertIsNone(store.get("one"))
        self.assertEqual([run.id for run in store.list()], ["three", "two"])

    def test_zero_limit_and_update(self):
        store = RunStore(max_runs=2)
        store.add(make_run("one"))
        store.add(make_run("one"))

        self.assertEqual(store.list(0), [])
        self.assertEqual(len(store.list()), 1)


if __name__ == "__main__":
    unittest.main()
