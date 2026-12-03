import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

from auth import require_access_token
from main import app, get_reasoning_orchestrator
from reasoning.models import ReasoningRun, ReasoningStep, StrategyKind, Usage


class FakeOrchestrator:
    async def run(self, request):
        return ReasoningRun(
            id="run_test",
            question=request.question,
            strategy=request.strategy,
            answer="不能直接并行化。",
            steps=[ReasoningStep(
                id="step-1",
                sequence=1,
                kind="conclude",
                title="结论",
                explanation="存在循环携带依赖。",
            )],
            model="deepseek-test",
            usage=Usage(total_tokens=12),
            duration_ms=5,
        )


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.dependency_overrides[get_reasoning_orchestrator] = lambda: FakeOrchestrator()
        app.dependency_overrides[require_access_token] = lambda: None
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["service"], "reasoning-flow")

    def test_create_reasoning_run(self):
        response = self.client.post("/api/v1/reasoning/runs", json={
            "question": "该循环可以并行吗？",
            "strategy": StrategyKind.STRUCTURED.value,
            "thinking": True,
        })
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["id"], "run_test")
        self.assertEqual(payload["steps"][0]["kind"], "conclude")

    def test_list_questions_and_get_hint(self):
        response = self.client.get("/api/v1/questions")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 20)
        self.assertNotIn("reference_answer", response.json()[0])
        self.assertNotIn("hints", response.json()[0])

        hint = self.client.get("/api/v1/questions/dep-002/hints/1")
        self.assertEqual(hint.status_code, 200)
        self.assertEqual(hint.json()["level"], 1)

    def test_unknown_question_is_404(self):
        response = self.client.get("/api/v1/questions/not-found")
        self.assertEqual(response.status_code, 404)

        run = self.client.post("/api/v1/reasoning/runs", json={
            "question_id": "not-found",
            "question": "这是一个足够长的问题",
            "strategy": "direct",
        })
        self.assertEqual(run.status_code, 404)


if __name__ == "__main__":
    unittest.main()
