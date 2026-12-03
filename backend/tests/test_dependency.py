import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parallel.dependency_graph import analyze_dependencies, parse_affine
from engine.lexer import tokenize


class DependencyAnalyzerTests(unittest.TestCase):
    def _analyze(self, code):
        return analyze_dependencies(code)

    def test_basic_loop_is_parallelizable(self):
        r = self._analyze("for (int i = 0; i < 256; i++) { a[i] = b[i] + c[i] * 2; }")
        self.assertTrue(r["supported"])
        self.assertTrue(r["parallelizable"])
        self.assertEqual(r["edges"], [])

    def test_carried_dep_has_raw_distance_one(self):
        r = self._analyze("for (int i = 1; i < 256; i++) { a[i] = a[i-1] + b[i]; }")
        self.assertFalse(r["parallelizable"])
        self.assertEqual(len(r["edges"]), 1)
        self.assertEqual(r["edges"][0]["type"], "RAW")
        self.assertEqual(r["edges"][0]["distance"], 1)

    def test_distance_two(self):
        r = self._analyze("for (int i = 2; i < 256; i++) { a[i] = a[i-2] + c[i]; }")
        self.assertFalse(r["parallelizable"])
        self.assertEqual(r["edges"][0]["type"], "RAW")
        self.assertEqual(r["edges"][0]["distance"], 2)

    def test_different_arrays_no_dependence(self):
        r = self._analyze("for (int i = 0; i < 256; i++) { a[i] = b[i-1] + c[i]; }")
        self.assertTrue(r["parallelizable"])
        self.assertEqual(r["edges"], [])

    def test_reduction_is_not_parallelizable(self):
        r = self._analyze("int sum = 0; for (int i = 0; i < 256; i++) { sum += a[i]; }")
        self.assertFalse(r["parallelizable"])
        self.assertIn("scalar_reduction", r["notes"])

    def test_stencil_read_only_source_is_parallelizable(self):
        r = self._analyze(
            "for (int i = 1; i < 255; i++) { b[i] = (a[i-1] + a[i] + a[i+1]) / 3; }"
        )
        self.assertTrue(r["parallelizable"])

    def test_spec2000_same_iteration_read_write(self):
        r = self._analyze("for (int i = 0; i < 1024; i++) { x[i] = alpha * y[i] + x[i]; }")
        self.assertTrue(r["parallelizable"])

    def test_nested_loop_is_unsupported(self):
        code = (
            "for (int i = 0; i < N; i++)\n"
            "    for (int j = 0; j < N; j++)\n"
            "        c[i][j] += a[i][k] * b[k][j];"
        )
        r = self._analyze(code)
        self.assertFalse(r["supported"])
        self.assertIn("multi_loop", r["notes"])

    def test_no_for_is_unsupported(self):
        r = self._analyze("int x = 42;")
        self.assertFalse(r["supported"])

    def test_parse_affine_forms(self):
        def af(expr):
            toks = [t for t in tokenize(expr) if t["kind"] != "EOF"]
            return parse_affine(toks, "i")

        self.assertEqual(af("i"), (1, 0))
        self.assertEqual(af("i-1"), (1, -1))
        self.assertEqual(af("i+2"), (1, 2))
        self.assertEqual(af("3"), (0, 3))
        self.assertIsNone(af("j"))
        self.assertIsNone(af("i*2"))


if __name__ == "__main__":
    unittest.main()
