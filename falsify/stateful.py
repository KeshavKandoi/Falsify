"""Bounded sequence generation over pure transition functions."""

from __future__ import annotations

import ast
import time
from collections.abc import Callable
from typing import Any

from hypothesis import Phase, find, settings
from hypothesis import strategies as st
from hypothesis.errors import NoSuchExample, Unsatisfiable

from .contracts import Clause, Contract
from .model import Path
from .repository import Symbol


def first_violation(
    contract: Contract,
    clause: Clause,
    steps: list[dict[str, Any]],
    transition: Callable[[int, dict[str, Any]], Any],
) -> int | None:
    assert contract.sequence is not None
    state = contract.sequence.initial
    state_type = type(state)
    for index, action in enumerate(steps):
        values = action | {contract.sequence.state: state}
        if not all(item.expression.evaluate(values) for item in contract.domain):
            return None
        result = transition(index, values)
        if type(result) is not state_type:
            raise ValueError("Transition returned an unexpected state type")
        if not clause.expression.evaluate(values | {"result": result}):
            return index
        state = result
    return None


def hunt_sequence(
    symbol: Symbol,
    contract: Contract,
    clause: Clause,
    paths: list[Path],
    maximum: int,
    deadline: float,
) -> tuple[dict[str, Any] | None, int]:
    from .search import evaluate

    assert contract.sequence is not None
    integers = {0, 1, -1}
    strings = {"", "a"}
    for node in ast.walk(symbol.node):
        if isinstance(node, ast.Constant):
            if type(node.value) is int:
                integers.update((node.value, node.value + 1, node.value - 1))
            elif isinstance(node.value, str) and len(node.value) <= 32 and node.value.isascii():
                strings.add(node.value)
    generators: dict[str, Any] = {
        "int": st.sampled_from(sorted(integers, key=lambda value: (abs(value), value)))
        | st.integers(-32, 32),
        "bool": st.booleans(),
        "str": st.sampled_from(sorted(strings)),
    }
    action = st.fixed_dictionaries(
        {
            name: generators[kind]
            for name, kind in contract.inputs.items()
            if name != contract.sequence.state
        }
    )
    count = 0
    witness = None

    def check(steps: list[dict[str, Any]]) -> bool:
        nonlocal count, witness
        if time.monotonic() >= deadline:
            raise TimeoutError("Sequence search ran out of time")
        count += 1
        index = first_violation(contract, clause, steps, lambda _, values: evaluate(paths, values))
        if index is None:
            return False
        witness = steps[: index + 1]
        return True

    try:
        steps = find(
            st.lists(action, min_size=1, max_size=8),
            check,
            settings=settings(
                max_examples=maximum,
                derandomize=True,
                database=None,
                deadline=None,
                phases=(Phase.generate, Phase.shrink),
            ),
        )
        check(steps)
    except (NoSuchExample, Unsatisfiable):
        return None, count
    except TimeoutError:
        if witness is None:
            raise
    return {"steps": witness}, count
