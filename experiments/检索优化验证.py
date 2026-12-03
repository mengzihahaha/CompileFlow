"""Reproduce a small retrieval ablation and text-processing checks.

Run from any directory:
  python 检索优化验证.py
  python 检索优化验证.py --save
  python 检索优化验证.py --check

Uses only the five seed topics and twenty bundled chunks. Queries and targets
are fixed before ranking; this is a small engineering probe, not a user study.
"""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "backend"
sys.path.insert(0, str(BACKEND))

from materials.context import MAX_TEXT_PAGES, _select_text_indices
from materials.extract import _clean_pdf_text
from retrieval.corpus import CHUNKS
from retrieval.retriever import build_index, score_chunk, tokenize


OUTPUT = HERE / "检索优化记录.json"
OLD_TERM = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]*|\d+(?:\.\d+)?|[\u3400-\u9fff]+")

PROBES = (
    ("遇到 == 时为什么不拆成两个等号？", "lex-02"),
    ("怎样由正则规则得到每个字符只有一种后继的扫描器？", "lex-03"),
    ("表达式的括号不见了，树如何体现先算乘法？", "ast-01"),
    ("为什么改掉寄存器名字就能解除 WAR？", "dep-02"),
    ("上一轮把结果写好，下一轮才能用，这两轮相差多少？", "dep-03"),
    ("生产者写的数据被消费者读取，调换次序会变值吗？", "dep-01"),
    ("紧跟在 lw 后的 add 能靠旁路消掉等待吗？", "pipe-03"),
    ("条件跳转猜错时年轻指令要怎么处理？", "pipe-04"),
    ("LB 和 LBU 读到最高位为一的字节有什么差别？", "riscv-02"),
    ("子函数动了 s2，返回前要恢复吗？", "riscv-04"),
    ("最后一批不足一整向量时，指针每轮前进几个字节？", "rvv-03"),
    ("掩码关闭的元素与尾部元素是否一定保留原值？", "rvv-04"),
)


def old_bigram_tokenize(text: str) -> list[str]:
    terms: list[str] = []
    for match in OLD_TERM.finditer(text.lower()):
        value = match.group(0)
        if "\u3400" <= value[0] <= "\u9fff":
            terms.extend(value)
            terms.extend(value[index:index + 2] for index in range(len(value) - 1))
        else:
            terms.append(value)
    return terms


def build_variant_index(tokenizer, locator_repetitions: int):
    terms = {
        chunk.id: Counter(tokenizer(chunk.text + (" " + chunk.locator) * locator_repetitions))
        for chunk in CHUNKS
    }
    total_terms = sum(sum(frequencies.values()) for frequencies in terms.values())
    average_length = total_terms / len(terms) if terms else 0.0
    document_frequency: Counter = Counter()
    for frequencies in terms.values():
        for term in frequencies:
            document_frequency[term] += 1
    return terms, average_length, document_frequency


def rank(query: str, target: str, index, allowed_sources: set[str] | None = None) -> dict:
    frequencies_by_id, average_length, document_frequency = index[:3]
    query_terms = index[3](query)
    total_chunks = len(frequencies_by_id)
    candidates = []
    for chunk in CHUNKS:
        if allowed_sources is not None and chunk.source_id not in allowed_sources:
            continue
        frequencies = frequencies_by_id[chunk.id]
        score = score_chunk(
            query_terms, frequencies, sum(frequencies.values()), average_length,
            document_frequency, total_chunks,
        )
        if score > 0:
            candidates.append((score, chunk.id))
    candidates.sort(key=lambda item: (-item[0], item[1]))
    ids = [chunk_id for _, chunk_id in candidates]
    return {
        "target_rank": ids.index(target) + 1 if target in ids else None,
        "top4": ids[:4],
    }


def evaluate(name: str, tokenizer, locator_repetitions: int) -> dict:
    base = build_variant_index(tokenizer, locator_repetitions)
    # Carry the tokenizer with the immutable index tuple for rank().
    index = (*base, tokenizer)
    rows = []
    for query, target in PROBES:
        target_source = next(chunk.source_id for chunk in CHUNKS if chunk.id == target)
        rows.append({
            "query": query,
            "target": target,
            "all": rank(query, target, index),
            "module": rank(query, target, index, {target_source}),
        })
    metrics = {}
    for scope in ("all", "module"):
        ranks = [row[scope]["target_rank"] for row in rows]
        metrics[scope] = {
            f"top{k}": sum(value is not None and value <= k for value in ranks)
            for k in (1, 3, 4)
        }
        metrics[scope]["miss"] = sum(value is None for value in ranks)
    return {"name": name, "locator_repetitions": locator_repetitions, "metrics": metrics, "queries": rows}


def main() -> dict:
    variants = [
        evaluate("字符与相邻二元组（旧基线）", old_bigram_tokenize, 1),
        evaluate("jieba+专业词典（不加标题权重）", tokenize, 1),
        evaluate("当前：jieba+专业词典+标题词加权", tokenize, 2),
    ]

    wrapped = _clean_pdf_text("重点关\n注到达间\n隔。 " + chr(0x1D441) + chr(0x1D461))
    attachment_pages = [
        "泊松过程的定义与性质，泊松过程是到达间隔服从指数分布的计数过程。",
        "泊松过程的到达间隔和参数关系。",
        *[f"编译原理第 {number} 页，讲解词法分析、语法树和数据依赖。" for number in range(3, 15)],
    ]
    selected = sorted(_select_text_indices(
        attachment_pages, "泊松过程的到达间隔服从什么分布", MAX_TEXT_PAGES,
    ))
    total_chars = sum(len(text) for text in attachment_pages)
    selected_chars = sum(len(attachment_pages[index]) for index in selected)
    hashes = {}
    for relative in (
        "retrieval/retriever.py", "materials/extract.py", "materials/context.py",
        "retrieval/importing.py", "retrieval/store.py", "reasoning/orchestrator.py",
    ):
        hashes[relative] = hashlib.sha256((BACKEND / relative).read_bytes()).hexdigest()
    return {
        "scope": "五个种子主题、二十个内置片段、预先指定目标的十二条工程查询；非真实学生样本",
        "versions": {package: version(package) for package in ("jieba", "pypdf", "pypdfium2")},
        "code_sha256": hashes,
        "variants": variants,
        "pdf_cleaning_fixture": {
            "text": wrapped,
            "merged_chinese_wraps": "重点关注到达间隔。" in wrapped,
            "math_italic_mapped": "N" in wrapped and "t" in wrapped and chr(0x1D441) not in wrapped,
        },
        "long_attachment_fixture": {
            "total_pages": len(attachment_pages),
            "kept_pages_1_based": [index + 1 for index in selected],
            "max_text_pages": MAX_TEXT_PAGES,
            "input_chars": total_chars,
            "selected_chars": selected_chars,
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = main()
    serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.save:
        OUTPUT.write_text(serialized, encoding="utf-8")
    if args.check and json.loads(OUTPUT.read_text(encoding="utf-8")) != result:
        raise SystemExit("检索优化记录与当前代码复算结果不同")
    for variant in result["variants"]:
        print(variant["name"], variant["metrics"])
    print("PDF 清洗：", result["pdf_cleaning_fixture"])
    print("附件筛选：", result["long_attachment_fixture"])
