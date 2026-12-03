"""从项目根目录或任意目录运行；只使用进程内 Mock，不读取 .env。--save 保存逐项记录。"""
import argparse
import hashlib
import json
import os
import platform
import sys
import tempfile
from collections import Counter
from importlib.metadata import version
from itertools import permutations
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "backend"
sys.path.insert(0, str(BACKEND))
_TEMP_DATA = tempfile.TemporaryDirectory(prefix="learnflow-paper-replay-")
os.environ.update(
    LLM_PROVIDER="mock", DEEPSEEK_API_KEY="", APP_ACCESS_TOKEN="",
    COURSE_PATH=str(Path(_TEMP_DATA.name) / "courses.json"),
    CORPUS_PATH=str(Path(_TEMP_DATA.name) / "corpus.json"),
)

from fastapi.testclient import TestClient
from courses import get_question, list_questions
from main import app
from retrieval import retrieve
from retrieval.corpus import CHUNKS, DOCUMENTS
from verification import validate_answer

# 每个查询事先指定一段能够回答核心问题的摘要。排序之后不改标签。
PROBES = [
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
]
OUTSIDE = ["两核缓存的 MESI 写失效怎样传播？", "浮点除法器怎样选取 SRT 商数字？"]
# 第三列为本文按题意给出的人工判断，不用应用的标准答案给这些反例贴标签。
ANSWERS = [
    ("dep-002", "从 i-1 到 i 有 RAW 真依赖，距离为 1，不能任意并行，应按 i 递增串行。", "正确"),
    ("dep-002", "从 i-1 到 i 有 RAW 真依赖，距离为 1，因此所有迭代都可以任意并行。", "错误"),
    ("dep-002", "每一轮读的是紧前一轮写出的值，箭头指向后一轮，两轮相差一步，不能任意并行，应依次递增执行。", "正确"),
    ("pipe-002", "载入数据到访存末才产生，需插入 2 个气泡；第 1 个气泡之后还不能执行。", "错误"),
    ("pipe-003", "预测方案为 1+0.2×0.1×2=1.04，无预测为 1+0.2×2=1.40。", "正确"),
    ("pipe-003", "预测方案为 1.40，无预测固定停顿方案为 1.04。", "错误"),
    ("pipe-003", "预测方案为 1+0.2×0.1×2=1.04，无预测为 1+0.2×2=1.4。", "正确"),
    ("syn-001", "赋值(a, 减(加(b, 乘(c, d)), e))", "正确"),
]


def main(save):
    qs = list_questions()
    sources = {c.id: c.source_id for c in CHUNKS}
    data = {
        "environment": {"python": platform.python_version(), **{p: version(p) for p in ("fastapi", "pydantic", "httpx")}},
        "snapshot_sha256": {name: hashlib.sha256((BACKEND / name).read_bytes()).hexdigest() for name in (
            "courses/catalog.py", "retrieval/corpus.py", "retrieval/retriever.py", "llm/mock_provider.py",
            "reasoning/orchestrator.py", "verification/service.py", "evaluation/service.py",
        )},
        "catalog": {"questions": len(qs), "modules": dict(Counter(q.module for q in qs)),
                    "methods": dict(Counter(q.validator.kind if q.validator else "token_coverage" for q in qs)),
                    "documents": len(DOCUMENTS), "chunks": dict(Counter(sources.values()))},
    }
    runs, aggregates, reports = [], {}, []
    with TestClient(app) as client:
        for q in qs:
            ids = []
            for strategy in ("direct", "structured", "rag_structured"):
                r = client.post("/api/v1/reasoning/runs", json={"question": q.prompt, "question_id": q.id,
                                "strategy": strategy, "thinking": False}).raise_for_status().json()
                ids.append(r["id"])
                assert r["model"] == "reasoningflow-mock"
                retrieved = [c["id"] for c in r["citations"]]
                linked = [s["citation_ids"] for s in r["steps"]]
                assert all(i in retrieved for group in linked for i in group)
                row = dict(question=q.id, strategy=strategy, retrieved=retrieved, linked=linked,
                           steps=len(linked), status=r["verification"]["status"],
                           uncertain=sum(s["status"] == "uncertain" for s in r["steps"]))
                runs.append(row)
                a = aggregates.setdefault(strategy, Counter())
                a.update({"runs": 1, "steps": len(linked), "retrieved": len(retrieved),
                          "linked_steps": sum(bool(s) for s in linked), "runs_with_link": int(any(linked)),
                          "uncertain_steps": row["uncertain"], row["status"]: 1})
            report = client.post("/api/v1/evaluations", json={"run_ids": ids}).raise_for_status().json()
            reports.append([q.id, report["run_count"], len(report["strategies"])])
    data.update(runs=runs, aggregates=aggregates, reports=reports)
    rankings = []
    for text, target in PROBES:
        row = dict(query=text, target=target)
        for mode, allowed in (("all", None), ("topic", [sources[target]])):
            found = [c.id.removeprefix("cite-") for c in retrieve(text, source_ids=allowed, limit=4)]
            row[mode] = found
            row[mode + "_rank"] = found.index(target) + 1 if target in found else None
        rankings.append(row)
    data["retrieval_probes"] = rankings
    data["retrieval_hits"] = {mode: {f"top{k}": sum(0 < (r[mode + "_rank"] or 99) <= k for r in rankings)
                                    for k in (1, 3, 4)} for mode in ("all", "topic")}
    data["outside_probes"] = {t: [c.id for c in retrieve(t, limit=4)] for t in OUTSIDE}
    data["validator_probes"] = [{"question": q, "answer": a, "manual": m,
                                 "status": validate_answer(get_question(q), a).status} for q, a, m in ANSWERS]
    # 独立语义对照：四轮枚举是实验脚本，不接入平台，不调用任何外部编译器。
    cases = {}
    for name, iterations in (("independent", (1, 2, 3, 4)), ("distance1", (1, 2, 3, 4)),
                             ("distance2", (2, 3, 4, 5))):
        def evaluate(order):
            a = [10, 20, 0, 0, 0, 0] if name == "distance2" else [10, 0, 0, 0, 0, 0]
            b, c = [5, 6, 7, 8, 9, 10], [0, 1, 2, 3, 4, 5]
            for i in order:
                a[i] = (b[i-1] if name == "independent" else a[i-(2 if name == "distance2" else 1)]) + c[i]
            return a

        baseline = evaluate(iterations)
        rows = [{"order": o, "output": evaluate(o)} for o in permutations(iterations)]
        cases[name] = dict(serial=baseline, matches=sum(r["output"] == baseline for r in rows), orders=rows)
    data["schedule_oracle"] = cases
    if save:
        (HERE / "实验记录.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name in ("environment", "catalog", "aggregates", "retrieval_hits", "outside_probes", "validator_probes"):
        print(name, data[name])
    print("ranks", [(r["target"], r["all_rank"], r["topic_rank"]) for r in rankings])
    print("reference answer exceptions", [(r["question"],r["status"]) for r in runs if r["strategy"]=="direct" and r["status"]!="pass"])
    print("paired reports", len(reports), "schedules matching", {k:v["matches"] for k,v in cases.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    main(p.parse_args().save)
