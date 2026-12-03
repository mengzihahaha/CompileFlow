from collections import defaultdict

from evaluation.models import EvaluationReport, StrategyMetrics
from reasoning.models import ReasoningRun, StrategyKind


def _score(status: str | None) -> float:
    return {"pass": 1.0, "unknown": 0.5, "fail": 0.0}.get(status, 0.5)


def build_report(runs: list[ReasoningRun]) -> EvaluationReport:
    grouped: dict[StrategyKind, list[ReasoningRun]] = defaultdict(list)
    for run in runs:
        grouped[run.strategy].append(run)

    metrics = []
    for strategy in sorted(grouped, key=lambda item: item.value):
        strategy_runs = grouped[strategy]
        statuses = [run.verification.status if run.verification else "unknown" for run in strategy_runs]
        cited_steps = sum(
            1 for run in strategy_runs for step in run.steps if step.citation_ids
        )
        all_steps = sum(len(run.steps) for run in strategy_runs)
        metrics.append(StrategyMetrics(
            strategy=strategy,
            runs=len(strategy_runs),
            passed=statuses.count("pass"),
            failed=statuses.count("fail"),
            unknown=statuses.count("unknown"),
            average_score=round(sum(_score(status) for status in statuses) / len(statuses), 4),
            average_tokens=round(sum(run.usage.total_tokens for run in strategy_runs) / len(strategy_runs), 2),
            average_latency_ms=round(sum(run.duration_ms for run in strategy_runs) / len(strategy_runs), 2),
            citation_coverage=round(cited_steps / all_steps, 4) if all_steps else 0.0,
        ))

    return EvaluationReport(
        run_count=len(runs),
        question_count=len({run.question_id or run.question for run in runs}),
        strategies=metrics,
    )
