"""受限 C 循环子集的循环依赖分析器。

用于「并行编译可视化」与学习平台的确定性证据来源：从一段源码计算出
循环中的数组读写实例、依赖边（RAW / WAR / WAW）、依赖距离，并据此判断
循环能否直接并行化。

支持的形态：单个规范 for 循环、单位步长、数组下标为循环变量的仿射表达式
（i、i±c）或常量；不处理多级循环、多维下标或非仿射下标，遇到时返回
``supported=False`` 并在 notes 中说明。
"""

from __future__ import annotations

from typing import Any

from engine.lexer import tokenize

_ASSIGN_OPS = {"ASSIGN", "PLUS_ASSIGN", "MINUS_ASSIGN", "STAR_ASSIGN", "DIV_ASSIGN"}


def _parse_int(value: str) -> int:
    value = value.strip()
    if value.lower().startswith("0x"):
        return int(value, 16)
    return int(value, 10)


def parse_affine(index_tokens: list[dict], loop_var: str) -> tuple[int, int] | None:
    """把 ``[i]``、``[i-1]``、``[i+2]``、``[3]`` 解析成 (coeff, const)。

    只接受循环变量自身的仿射形式或纯常量，否则返回 None。
    """
    ts = [t for t in index_tokens if t["kind"] != "EOF"]
    if not ts:
        return None
    if len(ts) == 1:
        t = ts[0]
        if t["kind"] == "IDENTIFIER" and t["value"] == loop_var:
            return (1, 0)
        if t["kind"] == "INTEGER":
            return (0, _parse_int(t["value"]))
        return None
    if len(ts) == 3:
        a, op, b = ts[0], ts[1], ts[2]
        if a["kind"] == "IDENTIFIER" and a["value"] == loop_var and b["kind"] == "INTEGER":
            if op["kind"] == "PLUS":
                return (1, _parse_int(b["value"]))
            if op["kind"] == "MINUS":
                return (1, -_parse_int(b["value"]))
        return None
    return None


def _read_index(toks: list[dict], i: int) -> tuple[list[dict], int]:
    """toks[i] 是 '['，返回 (括号内 token, 括号后下标)。"""
    depth = 0
    content: list[dict] = []
    j = i + 1
    while j < len(toks):
        kind = toks[j]["kind"]
        if kind == "LBRACKET":
            depth += 1
            content.append(toks[j])
            j += 1
            continue
        if kind == "RBRACKET":
            if depth == 0:
                return content, j + 1
            depth -= 1
            content.append(toks[j])
            j += 1
            continue
        content.append(toks[j])
        j += 1
    return content, j


def collect_array_accesses(tokens: list[dict], loop_var: str) -> list[dict]:
    """从 token 流中提取所有 ``IDENT [ ... ]`` 数组访问。"""
    accesses: list[dict] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if (
            t["kind"] == "IDENTIFIER"
            and i + 1 < len(tokens)
            and tokens[i + 1]["kind"] == "LBRACKET"
        ):
            content, j = _read_index(tokens, i + 1)
            multi_dim = j < len(tokens) and tokens[j]["kind"] == "LBRACKET"
            affine = None if multi_dim else parse_affine(content, loop_var)
            accesses.append(
                {
                    "array": t["value"],
                    "index": "".join(c["value"] for c in content),
                    "affine": affine,
                    "multi_dim": multi_dim,
                }
            )
            i = j
            continue
        i += 1
    return accesses


def _parse_statement(tokens: list[dict], loop_var: str) -> dict | None:
    op_idx = None
    for idx, t in enumerate(tokens):
        if t["kind"] in _ASSIGN_OPS:
            op_idx = idx
            break
    if op_idx is None:
        return None
    lhs = tokens[:op_idx]
    rhs = tokens[op_idx + 1:]

    lhs_accesses = collect_array_accesses(lhs, loop_var)
    if lhs_accesses:
        a = lhs_accesses[0]
        write = {
            "kind": "array",
            "array": a["array"],
            "index": a["index"],
            "affine": a["affine"],
            "multi_dim": a["multi_dim"],
        }
    else:
        scalar = next((t["value"] for t in lhs if t["kind"] == "IDENTIFIER"), "sum")
        write = {"kind": "scalar", "array": scalar, "index": "", "affine": None, "multi_dim": False}

    reads = [
        {
            "array": a["array"],
            "index": a["index"],
            "affine": a["affine"],
            "multi_dim": a["multi_dim"],
        }
        for a in collect_array_accesses(rhs, loop_var)
    ]
    return {"write": write, "reads": reads}


def _find_matching(toks: list[dict], start: int, open_kind: str, close_kind: str) -> int | None:
    depth = 0
    for j in range(start, len(toks)):
        kind = toks[j]["kind"]
        if kind == open_kind:
            depth += 1
        elif kind == close_kind:
            depth -= 1
            if depth == 0:
                return j
    return None


def analyze_dependencies(source: str) -> dict[str, Any]:
    tokens = [t for t in tokenize(source) if t["kind"] != "EOF"]
    result: dict[str, Any] = {
        "supported": True,
        "multi_loop": False,
        "loop_variable": None,
        "start": None,
        "bound": None,
        "step": 1,
        "statements": [],
        "accesses": [],
        "edges": [],
        "parallelizable": None,
        "verdict": "",
        "notes": [],
    }

    for_count = sum(1 for t in tokens if t["kind"] == "KEYWORD" and t["value"] == "for")
    if for_count > 1:
        result.update(supported=False, multi_loop=True, parallelizable=None)
        result["verdict"] = "检测到多级循环，当前分析子集仅支持单个规范 for 循环。"
        result["notes"].append("multi_loop")
        return result

    for_idx = next(
        (i for i, t in enumerate(tokens) if t["kind"] == "KEYWORD" and t["value"] == "for"),
        None,
    )
    if for_idx is None:
        result.update(supported=False, parallelizable=None)
        result["verdict"] = "未检测到 for 循环。"
        result["notes"].append("no_for")
        return result

    lparen = for_idx + 1
    if tokens[lparen]["kind"] != "LPAREN":
        result.update(supported=False, parallelizable=None)
        result["verdict"] = "for 循环头格式不受支持。"
        result["notes"].append("bad_header")
        return result

    rparen = _find_matching(tokens, lparen, "LPAREN", "RPAREN")
    if rparen is None:
        result.update(supported=False, parallelizable=None)
        result["verdict"] = "for 循环头不完整。"
        result["notes"].append("bad_header")
        return result

    header = tokens[lparen + 1:rparen]
    loop_var = None
    start = None
    bound = None
    step = 1
    for i, t in enumerate(header):
        if t["kind"] == "IDENTIFIER" and loop_var is None:
            loop_var = t["value"]
        elif t["kind"] == "ASSIGN" and start is None and i + 1 < len(header):
            nxt = header[i + 1]
            if nxt["kind"] == "INTEGER":
                start = nxt["value"]
        elif t["kind"] in ("LT", "LE", "GT", "GE") and bound is None and i + 1 < len(header):
            nxt = header[i + 1]
            if nxt["kind"] == "INTEGER":
                bound = nxt["value"]

    if loop_var is None:
        result.update(supported=False, parallelizable=None)
        result["verdict"] = "无法识别循环变量。"
        result["notes"].append("bad_header")
        return result

    result["loop_variable"] = loop_var
    result["start"] = start
    result["bound"] = bound
    result["step"] = step

    lbrace = rparen + 1
    if tokens[lbrace]["kind"] != "LBRACE":
        result.update(supported=False, parallelizable=None)
        result["verdict"] = "未找到循环体。"
        result["notes"].append("bad_body")
        return result

    rbrace = _find_matching(tokens, lbrace, "LBRACE", "RBRACE")
    if rbrace is None:
        result.update(supported=False, parallelizable=None)
        result["verdict"] = "循环体不完整。"
        result["notes"].append("bad_body")
        return result

    body = tokens[lbrace + 1:rbrace]

    statements: list[dict] = []
    current: list[dict] = []
    for t in body:
        if t["kind"] == "SEMICOLON":
            if current:
                stmt = _parse_statement(current, loop_var)
                if stmt is not None:
                    stmt["line"] = t["line"]
                    statements.append(stmt)
                current = []
        else:
            current.append(t)
    if current:
        stmt = _parse_statement(current, loop_var)
        if stmt is not None:
            stmt["line"] = current[0]["line"] if current else None
            statements.append(stmt)

    result["statements"] = statements

    if any(
        s["write"]["multi_dim"] or any(r["multi_dim"] for r in s["reads"])
        for s in statements
    ):
        result.update(supported=False, parallelizable=None)
        result["verdict"] = "检测到多维数组下标，当前分析子集仅支持一维仿射下标。"
        result["notes"].append("multi_dim")
        return result

    writes: list[dict] = []
    reads: list[dict] = []
    for s in statements:
        w = s["write"]
        if w["kind"] == "array" and w["affine"] is not None:
            writes.append(w)
        elif w["kind"] == "scalar":
            result["notes"].append("scalar_reduction")
        for r in s["reads"]:
            if r["affine"] is not None:
                reads.append(r)

    for w in writes:
        result["accesses"].append(
            {"role": "write", "array": w["array"], "index": w["index"], "affine": w["affine"]}
        )
    for r in reads:
        result["accesses"].append(
            {"role": "read", "array": r["array"], "index": r["index"], "affine": r["affine"]}
        )

    edges: list[dict] = []

    def _edge(type_, source_, target_, distance_, desc_):
        edges.append(
            {
                "type": type_,
                "source": source_,
                "target": target_,
                "distance": distance_,
                "description": desc_,
            }
        )

    seen_pairs: set[tuple] = set()

    for w in writes:
        cw, ew = w["affine"]
        if cw != 1:
            continue
        for r in reads:
            if r["array"] != w["array"]:
                continue
            cr, er = r["affine"]
            if cr != 1:
                continue
            distance = ew - er
            if distance == 0:
                continue
            if distance > 0:
                key = (w["array"], "RAW", distance)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                _edge(
                    "RAW",
                    f"{w['array']}[i{('' if ew == 0 else ('+' + str(ew) if ew > 0 else str(ew)))}]",
                    f"{r['array']}[i{('' if er == 0 else ('+' + str(er) if er > 0 else str(er)))}]",
                    distance,
                    f"{w['array']} 在第 i 轮写入，第 i+{distance} 轮读取（读后写，真依赖）。",
                )
            else:
                key = (w["array"], "WAR", -distance)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                _edge(
                    "WAR",
                    f"{r['array']}[i{('' if er == 0 else ('+' + str(er) if er > 0 else str(er)))}]",
                    f"{w['array']}[i{('' if ew == 0 else ('+' + str(ew) if ew > 0 else str(ew)))}]",
                    -distance,
                    f"{w['array']} 在第 i 轮读取，第 i+{-distance} 轮写入（写后读，反依赖）。",
                )

    for i, w1 in enumerate(writes):
        if w1["affine"][0] != 1:
            continue
        for w2 in writes[i + 1:]:
            if w2["array"] != w1["array"] or w2["affine"][0] != 1:
                continue
            distance = w1["affine"][1] - w2["affine"][1]
            if distance == 0:
                continue
            key = (w1["array"], "WAW", abs(distance))
            if key in seen_pairs:
                continue
            seen_pairs.add(key)
            _edge(
                "WAW",
                f"{w1['array']}[i{('' if w1['affine'][1] == 0 else ('+' + str(w1['affine'][1]) if w1['affine'][1] > 0 else str(w1['affine'][1])))}]",
                f"{w2['array']}[i{('' if w2['affine'][1] == 0 else ('+' + str(w2['affine'][1]) if w2['affine'][1] > 0 else str(w2['affine'][1])))}]",
                abs(distance),
                f"{w1['array']} 在相差 {abs(distance)} 的迭代间重复写入（输出依赖）。",
            )

    result["edges"] = edges

    has_carried_raw = any(e["type"] == "RAW" for e in edges)
    has_scalar_reduction = "scalar_reduction" in result["notes"]

    if has_carried_raw:
        result["parallelizable"] = False
        result["verdict"] = "存在循环携带的真依赖（RAW），不能直接并行化。"
    elif has_scalar_reduction:
        result["parallelizable"] = False
        result["verdict"] = "存在标量累加（归约），不能直接并行化，需做归约变换。"
    else:
        result["parallelizable"] = True
        result["verdict"] = "未发现循环携带依赖，可以并行化（或向量化）。"

    return result
