"""Rank explicitly bound targets and reserve deterministic exploration slots."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from statistics import mean

from .repository import Symbol


@dataclass(frozen=True)
class History:
    visits: int = 0
    confirmations: int = 0
    unresolved: int = 0
    covered: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Target:
    symbol: Symbol
    clauses: frozenset[str]
    lexical_ranks: tuple[int, ...]
    semantic_ranks: tuple[int, ...]
    history: History = History()

    @property
    def name(self) -> str:
        return self.symbol.name

    def hybrid_score(self) -> float:
        branches = sum(isinstance(node, ast.If) for node in ast.walk(self.symbol.node))
        coverage = len(self.clauses - self.history.covered) / max(1, len(self.clauses))
        lexical = mean(1 / rank for rank in self.lexical_ranks)
        semantic = mean(1 / rank for rank in self.semantic_ranks)
        follow_up = min(
            1, (self.history.confirmations + self.history.unresolved) / max(1, self.history.visits)
        )
        return 3 * semantic + 2 * lexical + coverage + min(branches, 8) / 8 + follow_up


def plan(targets: list[Target], mode: str, budget: int | None) -> list[tuple[str, str]]:
    """Fixed-size ranking for explicit bindings, with one exploration slot per three."""
    limit = min(budget if budget is not None else len(targets), len(targets))
    if mode in {"lexical", "semantic"}:

        def rank(target: Target) -> int:
            return min(target.lexical_ranks if mode == "lexical" else target.semantic_ranks)

        return [(target.name, mode) for target in sorted(targets, key=rank)[:limit]]
    ranked = sorted(targets, key=lambda item: (-item.hybrid_score(), item.name))
    selected: list[tuple[str, str]] = []
    for slot in range(limit):
        explore = (slot + 1) % 3 == 0 or (
            slot == limit - 1
            and limit < len(targets)
            and limit < 3
            and (limit > 1 or any(item.history.visits for item in ranked))
        )
        if explore:
            # Defer the leading candidate when possible. Prefer least-visited targets, then
            # lower rank among ties so exploration can sample beyond the immediate shortlist.
            pool = ranked
            chosen = min(enumerate(pool), key=lambda pair: (pair[1].history.visits, -pair[0]))[1]
        else:
            chosen = ranked[0]
        selected.append((chosen.name, "exploration" if explore else "hybrid"))
        ranked.remove(chosen)
    return selected
