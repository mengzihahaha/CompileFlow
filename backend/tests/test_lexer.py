import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.lexer import lexer, tokenize, keywords


class LexerTests(unittest.TestCase):
    def test_keywords(self):
        source = "int float double char void return if else while for do break continue switch case default struct union enum typedef const static extern volatile register signed unsigned long short sizeof auto goto"
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        self.assertTrue(all(k == "KEYWORD" for k in kinds), f"Expected all KEYWORD, got {kinds}")
        self.assertEqual(len(kinds), len(keywords), f"Expected {len(keywords)} keywords")

    def test_identifiers(self):
        source = "foo bar_1 _baz x123"
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        self.assertEqual(kinds, ["IDENTIFIER", "IDENTIFIER", "IDENTIFIER", "IDENTIFIER"])

    def test_integers(self):
        source = "0 42 0xFF 0755"
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        self.assertEqual(kinds, ["INTEGER", "INTEGER", "INTEGER", "INTEGER"])
        values = [t["value"] for t in tokens if t["kind"] != "EOF"]
        self.assertEqual(values, ["0", "42", "0xFF", "0755"])

    def test_floats(self):
        source = "3.14 0.5 1e10 2.0e-3"
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        self.assertEqual(kinds, ["FLOAT", "FLOAT", "FLOAT", "FLOAT"])

    def test_strings(self):
        source = '"hello world" "escape\\nhere"'
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        self.assertEqual(kinds, ["STRING", "STRING"])

    def test_operators(self):
        source = "+ - * / % = == != < > <= >= && || ! & | ^ ~ << >> ++ -- += -= *= /= %= &= |= ^= <<= >>= ->"
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        expected = [
            "PLUS", "MINUS", "STAR", "DIV", "MOD",
            "ASSIGN", "EQ", "NE", "LT", "GT", "LE", "GE",
            "AND", "OR", "NOT",
            "BIT_AND", "BIT_OR", "BIT_XOR", "BIT_NOT",
            "LSHIFT", "RSHIFT",
            "INCREMENT", "DECREMENT",
            "PLUS_ASSIGN", "MINUS_ASSIGN", "STAR_ASSIGN", "DIV_ASSIGN", "MOD_ASSIGN",
            "AND_ASSIGN", "OR_ASSIGN", "XOR_ASSIGN",
            "LSHIFT_ASSIGN", "RSHIFT_ASSIGN",
            "ARROW",
        ]
        self.assertTrue(all(k in expected for k in kinds), f"Unexpected kinds: {kinds}")
        self.assertEqual(len(kinds), len(expected), f"Expected {len(expected)}, got {len(kinds)}: {kinds}")

    def test_delimiters(self):
        source = "( ) [ ] { } ; , . : ?"
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        expected = [
            "LPAREN", "RPAREN", "LBRACKET", "RBRACKET", "LBRACE", "RBRACE",
            "SEMICOLON", "COMMA", "DOT", "COLON", "QUESTION",
        ]
        self.assertEqual(kinds, expected)

    def test_comments_ignored(self):
        source = "/* block comment */ int x; // line comment"
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        self.assertEqual(kinds, ["KEYWORD", "IDENTIFIER", "SEMICOLON"])

    def test_line_numbers(self):
        source = "int\nfloat\nchar\n"
        tokens = tokenize(source)
        lines = [t["line"] for t in tokens if t["kind"] != "EOF"]
        self.assertEqual(lines, [1, 2, 3])

    def test_basic_loop(self):
        source = """for (int i = 0; i < 256; i++) {
    a[i] = b[i] + c[i] * 2;
}"""
        tokens = tokenize(source)
        kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
        self.assertIsNotNone(kinds[0])
        self.assertEqual([t["kind"] for t in tokens][-1], "EOF")

    def test_generator_yields(self):
        source = "int x = 42;"
        steps = list(lexer(source))
        self.assertGreater(len(steps), 0)
        emit_steps = [s for s in steps if s["type"] == "step_update" and s["data"].get("action") == "emit"]
        self.assertEqual(len(emit_steps), 5)  # int, x, =, 42, ;
        final = steps[-1]
        self.assertEqual(final["type"], "phase_done")
        self.assertEqual(final["phase"], "lexer")
        self.assertEqual(len(final["data"]["tokens"]), 6)  # int, x, =, 42, ;, EOF


if __name__ == "__main__":
    unittest.main()
