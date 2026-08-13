import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.lexer import lexer, tokenize, keywords


def test_keywords():
    source = "int float double char void return if else while for do break continue switch case default struct union enum typedef const static extern volatile register signed unsigned long short sizeof auto goto"
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    assert all(k == "KEYWORD" for k in kinds), f"Expected all KEYWORD, got {kinds}"
    assert len(kinds) == len(keywords), f"Expected {len(keywords)} keywords"


def test_identifiers():
    source = "foo bar_1 _baz x123"
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    assert kinds == ["IDENTIFIER", "IDENTIFIER", "IDENTIFIER", "IDENTIFIER"]


def test_integers():
    source = "0 42 0xFF 0755"
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    assert kinds == ["INTEGER", "INTEGER", "INTEGER", "INTEGER"]
    values = [t["value"] for t in tokens if t["kind"] != "EOF"]
    assert values == ["0", "42", "0xFF", "0755"]


def test_floats():
    source = "3.14 0.5 1e10 2.0e-3"
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    assert kinds == ["FLOAT", "FLOAT", "FLOAT", "FLOAT"]


def test_strings():
    source = '"hello world" "escape\\nhere"'
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    assert kinds == ["STRING", "STRING"]


def test_operators():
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
    assert all(k in expected for k in kinds), f"Unexpected kinds: {kinds}"
    assert len(kinds) == len(expected), f"Expected {len(expected)}, got {len(kinds)}: {kinds}"


def test_delimiters():
    source = "( ) [ ] { } ; , . : ?"
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    expected = [
        "LPAREN", "RPAREN", "LBRACKET", "RBRACKET", "LBRACE", "RBRACE",
        "SEMICOLON", "COMMA", "DOT", "COLON", "QUESTION",
    ]
    assert kinds == expected


def test_comments_ignored():
    source = "/* block comment */ int x; // line comment"
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    assert kinds == ["KEYWORD", "IDENTIFIER", "SEMICOLON"]


def test_line_numbers():
    source = "int\nfloat\nchar\n"
    tokens = tokenize(source)
    lines = [t["line"] for t in tokens if t["kind"] != "EOF"]
    assert lines == [1, 2, 3]


def test_basic_loop():
    source = """for (int i = 0; i < 256; i++) {
    a[i] = b[i] + c[i] * 2;
}"""
    tokens = tokenize(source)
    kinds = [t["kind"] for t in tokens if t["kind"] != "EOF"]
    assert kinds[0] is not None
    assert [t["kind"] for t in tokens][-1] == "EOF"


def test_generator_yields():
    source = "int x = 42;"
    steps = list(lexer(source))
    assert len(steps) > 0
    emit_steps = [s for s in steps if s["type"] == "step_update" and s["data"].get("action") == "emit"]
    assert len(emit_steps) == 5  # int, x, =, 42, ;
    final = steps[-1]
    assert final["type"] == "phase_done"
    assert final["phase"] == "lexer"
    assert len(final["data"]["tokens"]) == 6  # int, x, =, 42, ;, EOF


if __name__ == "__main__":
    test_keywords()
    test_identifiers()
    test_integers()
    test_floats()
    test_strings()
    test_operators()
    test_delimiters()
    test_comments_ignored()
    test_line_numbers()
    test_basic_loop()
    test_generator_yields()
    print("All lexer tests passed!")
