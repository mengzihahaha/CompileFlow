import re
from typing import Generator

keywords: set[str] = {
    "int", "float", "double", "char", "void",
    "if", "else", "while", "for", "do", "return", "break", "continue", "goto",
    "switch", "case", "default",
    "struct", "union", "enum", "typedef",
    "const", "static", "extern", "volatile", "register",
    "signed", "unsigned", "long", "short",
    "sizeof",
    "auto",
}

token_spec: list[tuple[str, str]] = [
    ("COMMENT_BLOCK", r"/\*[\s\S]*?\*/"),
    ("COMMENT_LINE", r"//[^\n]*"),
    ("FLOAT", r"\d+\.\d*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?|\d+[eE][+-]?\d+"),
    ("INTEGER", r"(0[xX][0-9a-fA-F]+|\d+)"),
    ("STRING", r'"[^"\\\n]*(\\.[^"\\\n]*)*"'),
    ("CHAR_LITERAL", r"'(\\.|[^'\\])'"),
    ("ELLIPSIS", r"\.\.\."),
    ("LSHIFT_ASSIGN", r"<<="),
    ("RSHIFT_ASSIGN", r">>="),
    ("ARROW", r"->"),
    ("INCREMENT", r"\+\+"),
    ("DECREMENT", r"--"),
    ("PLUS_ASSIGN", r"\+="),
    ("MINUS_ASSIGN", r"-="),
    ("STAR_ASSIGN", r"\*="),
    ("DIV_ASSIGN", r"/="),
    ("MOD_ASSIGN", r"%="),
    ("AND_ASSIGN", r"&="),
    ("OR_ASSIGN", r"\|="),
    ("XOR_ASSIGN", r"\^="),
    ("LE", r"<="),
    ("GE", r">="),
    ("EQ", r"=="),
    ("NE", r"!="),
    ("AND", r"&&"),
    ("OR", r"\|\|"),
    ("LSHIFT", r"<<"),
    ("RSHIFT", r">>"),
    ("PLUS", r"\+"),
    ("MINUS", r"-"),
    ("STAR", r"\*"),
    ("DIV", r"/"),
    ("MOD", r"%"),
    ("ASSIGN", r"="),
    ("LT", r"<"),
    ("GT", r">"),
    ("NOT", r"!"),
    ("BIT_AND", r"&"),
    ("BIT_OR", r"\|"),
    ("BIT_XOR", r"\^"),
    ("BIT_NOT", r"~"),
    ("QUESTION", r"\?"),
    ("COLON", r":"),
    ("SEMICOLON", r";"),
    ("COMMA", r","),
    ("DOT", r"\."),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("LBRACKET", r"\["),
    ("RBRACKET", r"\]"),
    ("LBRACE", r"\{"),
    ("RBRACE", r"\}"),
    ("HASH", r"#"),
    ("WHITESPACE", r"[ \t\r\n]+"),
    ("IDENTIFIER", r"[a-zA-Z_][a-zA-Z0-9_]*"),
]

token_re = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in token_spec), re.DOTALL | re.MULTILINE)


def lexer(source: str) -> Generator[dict, None, None]:
    tokens: list[dict] = []
    pos = 0
    line = 1
    col = 1
    step_count = 0

    for match in token_re.finditer(source):
        kind = match.lastgroup
        value = match.group()
        token_line = line
        token_col = col

        newlines = value.count("\n")
        if newlines:
            line += newlines
            col = len(value) - value.rfind("\n") if value.rfind("\n") >= 0 else col + len(value)
        else:
            col += len(value)

        if kind == "WHITESPACE":
            step_count += 1
            yield {
                "type": "step_update",
                "phase": "lexer",
                "step": step_count,
                "total_steps": 0,
                "data": {
                    "action": "scan",
                    "position": match.start(),
                    "length": len(value),
                    "char": value[0] if value else "",
                    "matched_text": value,
                    "tokens": [dict(t) for t in tokens],
                    "line": token_line,
                    "col": token_col,
                    "message": f"skipping whitespace",
                },
            }
            continue

        if kind in ("COMMENT_BLOCK", "COMMENT_LINE"):
            step_count += 1
            yield {
                "type": "step_update",
                "phase": "lexer",
                "step": step_count,
                "total_steps": 0,
                "data": {
                    "action": "comment",
                    "position": match.start(),
                    "length": len(value),
                    "char": value[:20],
                    "matched_text": value[:60] + ("..." if len(value) > 60 else ""),
                    "tokens": [dict(t) for t in tokens],
                    "line": token_line,
                    "col": token_col,
                    "message": f"skipping comment",
                },
            }
            continue

        token_kind = classify_token(kind, value)
        token = {
            "kind": token_kind,
            "value": value,
            "line": token_line,
            "col": token_col,
        }
        tokens.append(token)
        step_count += 1

        yield {
            "type": "step_update",
            "phase": "lexer",
            "step": step_count,
            "total_steps": 0,
            "data": {
                "action": "emit",
                "position": match.start(),
                "length": len(value),
                "char": value[0] if value else "",
                "matched_text": value,
                "tokens": [dict(t) for t in tokens],
                "new_token": dict(token),
                "line": token_line,
                "col": token_col,
                "message": f"emit token: {token_kind}({value})",
            },
        }

    eof_token = {"kind": "EOF", "value": "", "line": line, "col": col}
    tokens.append(eof_token)

    yield {
        "type": "phase_done",
        "phase": "lexer",
        "step": step_count + 1,
        "total_steps": step_count + 1,
        "data": {
            "action": "done",
            "position": len(source),
            "length": 0,
            "char": "",
            "matched_text": "",
            "tokens": [dict(t) for t in tokens],
            "new_token": dict(eof_token),
            "line": line,
            "col": col,
            "message": "lexer done",
        },
    }


def classify_token(kind: str, value: str) -> str:
    if kind == "IDENTIFIER" and value in keywords:
        return "KEYWORD"
    return kind


def tokenize(source: str) -> list[dict]:
    """Non-generator version for testing convenience."""
    tokens: list[dict] = []
    line = 1
    col = 1

    for match in token_re.finditer(source):
        kind = match.lastgroup
        value = match.group()
        token_line = line
        token_col = col

        newlines = value.count("\n")
        if newlines:
            line += newlines
            col = len(value) - value.rfind("\n") if value.rfind("\n") >= 0 else col + len(value)
        else:
            col += len(value)

        if kind in ("WHITESPACE", "COMMENT_BLOCK", "COMMENT_LINE"):
            continue

        tokens.append({
            "kind": classify_token(kind, value),
            "value": value,
            "line": token_line,
            "col": token_col,
        })

    tokens.append({"kind": "EOF", "value": "", "line": line, "col": col})
    return tokens
