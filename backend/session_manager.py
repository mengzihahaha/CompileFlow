from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Generator


class CompilerPhase(str, Enum):
    LEXER = "lexer"
    NFA = "nfa"
    DFA = "dfa"
    LL1_PARSER = "ll1_parser"
    LR_PARSER = "lr_parser"
    AST = "ast"
    ATTRIBUTE_GRAMMAR = "attribute_grammar"
    SEMANTIC = "semantic"
    SYMBOL_TABLE = "symbol_table"
    DEPENDENCY = "dependency"
    LOOP_TRANSFORM = "loop_transform"
    VECTORIZE = "vectorize"
    PARALLELIZE = "parallelize"
    PIPELINE = "pipeline"
    DAG_SCHEDULE = "dag_schedule"
    REGISTER_ALLOC = "register_alloc"


PHASE_ORDER: list[str] = [p.value for p in CompilerPhase]


def phase_index(phase: str) -> int:
    try:
        return PHASE_ORDER.index(phase)
    except ValueError:
        return 0


@dataclass
class CompilerSession:
    source: str
    current_phase: str = CompilerPhase.LEXER.value
    generators: dict[str, Generator] = field(default_factory=dict)
    step_history: dict[str, list] = field(default_factory=dict)
    cache: dict[str, Any] = field(default_factory=dict)
    speed_ms: int = 200
    is_playing: bool = False
    _play_task: Any = None

    def reset(self):
        self.current_phase = CompilerPhase.LEXER.value
        self.generators.clear()
        self.step_history.clear()
        self.cache.clear()
        self.is_playing = False
        self._play_task = None

    def _ensure_generator(self, phase: str):
        if phase in self.generators:
            return
        if phase == CompilerPhase.LEXER.value:
            from engine.lexer import lexer
            self.generators[phase] = lexer(self.source)
            self.step_history.setdefault(phase, [])

    def next_step(self, phase: str | None = None) -> dict | None:
        target = phase or self.current_phase
        self._ensure_generator(target)
        gen = self.generators.get(target)
        if gen is None:
            self.current_phase = target
            return {"type": "phase_done", "phase": target, "step": 0, "total_steps": 0, "data": {"tokens": self.cache.get("tokens", [])}}
        try:
            step = next(gen)
            self.step_history[target].append(step)
            self.current_phase = target
            return step
        except StopIteration:
            if target == CompilerPhase.LEXER.value and "tokens" not in self.cache:
                history = self.step_history.get(CompilerPhase.LEXER.value, [])
                last_step = history[-1] if history else None
                if last_step and "tokens" in last_step:
                    self.cache["tokens"] = last_step["tokens"]
            nxt = _next_phase(target)
            if nxt:
                self.current_phase = nxt
            return {"type": "phase_done", "phase": target, "step": len(self.step_history.get(target, [])), "total_steps": len(self.step_history.get(target, [])), "data": {"tokens": self.cache.get("tokens", [])}}

    def rewind_step(self) -> dict | None:
        phase = self.current_phase
        history = self.step_history.get(phase, [])
        if len(history) <= 1:
            return None
        history.pop()
        prev = history[-1]
        return {
            "type": "step_update",
            "phase": phase,
            "step": len(history),
            "total_steps": len(history),
            "data": prev,
        }


def _next_phase(current: str) -> str | None:
    idx = phase_index(current)
    if idx + 1 < len(PHASE_ORDER):
        return PHASE_ORDER[idx + 1]
    return None
