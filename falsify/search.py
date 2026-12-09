"""Cost-aware verification scheduling and counterexample search."""

from __future__ import annotations

import ast
import itertools
import time
from dataclasses import dataclass, field
from typing import Any

import z3
from hypothesis import Phase, find, settings
from hypothesis import strategies as st
from hypothesis.errors import NoSuchExample, Unsatisfiable

from .contracts import Clause, Contract, Kind, holds, symbolic_string
from .model import Path, concrete_value, inputs_for
from .repository import Symbol


@dataclass
class Outcome:
    status: str
    inputs: dict[str, Any] | None = None
    events: list[dict[str, Any]] = field(default_factory=list)


def schedule(
    mode: str,
    contract: Contract,
    paths: list[Path],
    category: str | None,
    feedback: dict[str, int] | None = None,
) -> list[str]:
    if contract.sequence is not None:
        return ["stateful"] if mode in {"adaptive", "fixed", "stateful"} else []
    if mode == "stateful":
        return []
    if mode == "fixed":
        return ["symbolic", "boundary", "property"]
    if mode != "adaptive":
        return [mode]
    scores = {"symbolic": 6, "boundary": 4, "property": 3}
    if "str" in contract.inputs.values() or len(paths) > 8:
        scores.update(symbolic=2, boundary=6, property=4)
    if category == "boundary":
        scores["boundary"] += 3
    for strategy, count in (feedback or {}).items():
        if strategy in scores:
            scores[strategy] += min(3, max(-3, count))
    return sorted(scores, key=lambda strategy: -scores[strategy])


def evaluate(paths: list[Path], values: dict[str, Any]) -> Any:
    replacements = [
        (z3.Const(name, value.sort()), value)
        for name, raw in values.items()
        for value in [
            z3.BoolVal(raw)
            if type(raw) is bool
            else z3.IntVal(raw)
            if type(raw) is int
            else symbolic_string(raw)
        ]
    ]

    def ground(term: Any) -> Any:
        return (
            z3.simplify(z3.substitute(term, *replacements))
            if isinstance(term, z3.ExprRef)
            else term
        )

    for path in paths:
        if all(
            z3.is_true(ground(term)) if isinstance(term, z3.ExprRef) else term
            for term in path.conditions
        ):
            value = ground(path.result)
            if isinstance(value, z3.ExprRef):
                kind: Kind = "bool" if z3.is_bool(value) else "int" if z3.is_int(value) else "str"
                return concrete_value(value, kind)
            return value
    raise RuntimeError("No symbolic path matched input")


def search(
    symbol: Symbol,
    contract: Contract,
    clause: Clause,
    paths: list[Path],
    mode: str,
    max_examples: int,
    deadline: float,
    category: str | None = None,
    feedback: dict[str, int] | None = None,
) -> Outcome:
    events: list[dict[str, Any]] = []
    variables = inputs_for(contract)

    def violates(values: dict[str, Any]) -> bool:
        if time.monotonic() >= deadline:
            raise TimeoutError("Verification budget exhausted")
        if not all(condition.expression.evaluate(values) for condition in contract.domain):
            return False
        return not holds(clause, values, evaluate(paths, values))

    plan = schedule(mode, contract, paths, category, feedback)
    if not plan:
        return Outcome("UNSUPPORTED", events=[{"strategy": mode, "status": "UNSUPPORTED"}])
    for strategy in plan:
        started = time.monotonic()
        candidate = None
        status = "NO_COUNTEREXAMPLE_FOUND"
        queries = 0
        try:
            if strategy == "symbolic":
                status = "VERIFIED_WITHIN_MODEL"
                for path in paths:
                    remaining = int((deadline - time.monotonic()) * 1000)
                    if remaining <= 0:
                        raise TimeoutError("Verification budget exhausted")
                    solver = z3.Solver()
                    solver.set(timeout=min(2000, remaining))
                    solver.add(
                        *path.conditions,
                        *(
                            condition.expression.evaluate(variables, True)
                            for condition in contract.domain
                        ),
                    )
                    solver.add(z3.Not(holds(clause, variables, path.result, True)))
                    queries += 1
                    check = solver.check()
                    if check == z3.sat:
                        model = solver.model()
                        try:
                            candidate = {
                                name: concrete_value(
                                    model.eval(variables[name], model_completion=True), kind
                                )
                                for name, kind in contract.inputs.items()
                            }
                        except ValueError:
                            status = "INCONCLUSIVE"
                            continue
                        break
                    if check == z3.unknown:
                        status = "INCONCLUSIVE"
            elif strategy == "boundary":
                strings = {"", "a", "0"}
                constants = {0, 1, -1}
                for node in ast.walk(symbol.node):
                    if isinstance(node, ast.Constant) and type(node.value) is int:
                        constants.update((node.value, -node.value))
                    if (
                        isinstance(node, ast.Constant)
                        and isinstance(node.value, str)
                        and len(node.value) <= 64
                        and node.value.isascii()
                    ):
                        strings.add(node.value)
                integers = sorted(
                    {n + offset for n in constants for offset in (-1, 0, 1)},
                    key=lambda n: (abs(n), n),
                )
                pools: dict[str, list[Any]] = {
                    "int": integers,
                    "bool": [False, True],
                    "str": sorted(strings, key=lambda value: (len(value), value)),
                }
                for items in itertools.islice(
                    itertools.product(*(pools[kind] for kind in contract.inputs.values())),
                    max_examples,
                ):
                    queries += 1
                    values = dict(zip(contract.inputs, items, strict=True))
                    if violates(values):
                        candidate = values
                        break
            elif strategy == "stateful":
                from .stateful import hunt_sequence

                candidate, queries = hunt_sequence(
                    symbol, contract, clause, paths, max_examples, deadline
                )
            elif strategy == "property":
                strategies: dict[str, Any] = {
                    "int": st.integers(min_value=-(2**32), max_value=2**32),
                    "bool": st.booleans(),
                    "str": st.text(
                        alphabet=st.characters(min_codepoint=32, max_codepoint=126), max_size=32
                    ),
                }

                def check_example(values: dict[str, Any]) -> bool:
                    nonlocal queries
                    queries += 1
                    return violates(values)

                try:
                    candidate = find(
                        st.fixed_dictionaries(
                            {name: strategies[kind] for name, kind in contract.inputs.items()}
                        ),
                        check_example,
                        settings=settings(
                            max_examples=max_examples,
                            derandomize=True,
                            database=None,
                            deadline=None,
                            phases=(Phase.generate, Phase.shrink),
                        ),
                    )
                except (NoSuchExample, Unsatisfiable):
                    pass
        except TimeoutError:
            status = "INCONCLUSIVE"
        if candidate is not None:
            before = candidate.copy()
            # Try numeric anchors and successive halvings while preserving the invariant failure.
            if strategy == "symbolic":
                for name, value in before.items():
                    if type(value) is not int:
                        continue
                    for smaller in (0, 1 if value > 0 else -1, value // 2):
                        if time.monotonic() >= deadline or abs(smaller) >= abs(
                            int(candidate[name])
                        ):
                            continue
                        proposed = candidate | {name: smaller}
                        try:
                            if violates(proposed):
                                candidate = proposed
                        except TimeoutError:
                            break
            status = "CANDIDATE"
            if candidate != before:
                events.append(
                    {
                        "strategy": "numeric_reduction",
                        "before": before,
                        "after": candidate,
                        "status": "REDUCED",
                    }
                )
        events.append(
            {
                "strategy": strategy,
                "status": status,
                "queries": queries,
                "seconds": time.monotonic() - started,
            }
        )
        if status in {"CANDIDATE", "VERIFIED_WITHIN_MODEL"}:
            return Outcome(status, candidate, events)
        if time.monotonic() >= deadline:
            break
    final = (
        "INCONCLUSIVE"
        if any(event["status"] == "INCONCLUSIVE" for event in events)
        else ("NO_COUNTEREXAMPLE_FOUND")
    )
    return Outcome(final, events=events)
