from collections import deque

from reasoning.models import ReasoningRun


class RunStore:
    def __init__(self, max_runs: int = 200):
        self._runs: dict[str, ReasoningRun] = {}
        self._order: deque[str] = deque()
        self._max_runs = max_runs

    def add(self, run: ReasoningRun) -> None:
        if run.id in self._runs:
            self._runs[run.id] = run
            return
        self._runs[run.id] = run
        self._order.append(run.id)
        while len(self._order) > self._max_runs:
            expired = self._order.popleft()
            self._runs.pop(expired, None)

    def get(self, run_id: str) -> ReasoningRun | None:
        return self._runs.get(run_id)

    def list(self, limit: int = 20) -> list[ReasoningRun]:
        if limit <= 0:
            return []
        ids = list(self._order)[-max(0, min(limit, self._max_runs)):]
        return [self._runs[run_id] for run_id in reversed(ids)]


run_store = RunStore()
