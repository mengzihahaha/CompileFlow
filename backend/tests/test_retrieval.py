import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from retrieval import CHUNKS, Citation, retrieve


class RetrievalTests(unittest.TestCase):
    def test_retrieves_relevant_rvv_passage(self):
        results = retrieve("RVV 中 vsetvli 如何实现向量长度无关编程？")

        self.assertTrue(results)
        self.assertIsInstance(results[0], Citation)
        self.assertEqual(results[0].source, "riscv-rvv")
        self.assertIn("vsetvli", results[0].quote)
        self.assertGreater(results[0].score, 0)
        self.assertEqual(results[0].id, "cite-rvv-01")

    def test_source_filter_restricts_results(self):
        results = retrieve(
            "数据冒险 RAW forwarding",
            source_ids=["riscv-pipeline"],
            limit=10,
        )

        self.assertTrue(results)
        self.assertTrue(all(result.source == "riscv-pipeline" for result in results))

    def test_empty_query_returns_no_results(self):
        self.assertEqual(retrieve(""), [])
        self.assertEqual(retrieve("  \n\t "), [])

    def test_corpus_has_required_coverage(self):
        self.assertGreaterEqual(len(CHUNKS), 12)
        combined = " ".join(chunk.text + chunk.locator for chunk in CHUNKS)
        for topic in ("词法", "AST", "数据依赖", "流水线冒险", "RVV"):
            self.assertIn(topic, combined)


if __name__ == "__main__":
    unittest.main()
