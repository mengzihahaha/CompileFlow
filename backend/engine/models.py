from dataclasses import dataclass, field


@dataclass
class Token:
    kind: str
    value: str
    line: int
    col: int


@dataclass
class ASTNode:
    kind: str
    value: str | None = None
    children: list["ASTNode"] = field(default_factory=list)
    attributes: dict = field(default_factory=dict)


@dataclass
class SymbolEntry:
    name: str
    kind: str
    type: str
    scope_level: int = 0
    attributes: dict = field(default_factory=dict)
