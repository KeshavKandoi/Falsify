"""Check whether a surviving mutant changes modeled behavior on a reviewed domain."""

from __future__ import annotations

import time
from typing import Any

import z3

from .contracts import Contract, symbolic_string
from .model import concrete_value, inputs_for, paths_for
from .repository import Symbol
from .search import evaluate


def difference(
    original: Symbol,
    mutant: Symbol,
    contracts: list[Contract],
    deadline: float,
) -> tuple[str, dict[str, Any] | None]:
    unknown = False
    for contract in contracts:
        try:
            before = paths_for(original, contract, 64)
            after = paths_for(mutant, contract, 64)
        except (TypeError, ValueError, SyntaxError):
            return "UNKNOWN", None
        variables = inputs_for(contract)
        domain = [clause.expression.evaluate(variables, True) for clause in contract.domain]
        for old in before:
            for new in after:
                remaining = int((deadline - time.monotonic()) * 1000)
                if remaining < 10:
                    return "UNKNOWN", None
                left, right = old.result, new.result
                if isinstance(left, dict) or isinstance(right, dict):
                    changed = isinstance(left, dict) != isinstance(right, dict)
                else:
                    if isinstance(left, str):
                        left = symbolic_string(left)
                    if isinstance(right, str):
                        right = symbolic_string(right)
                    changed = left != right
                solver = z3.Solver()
                solver.set(timeout=min(200, remaining))
                solver.add(*domain, *old.conditions, *new.conditions, changed)
                result = solver.check()
                if result == z3.sat:
                    if contract.sequence is not None:
                        # A changed one-step state may be unreachable from the initial state.
                        unknown = True
                        continue
                    model = solver.model()
                    try:
                        witness = {
                            name: concrete_value(
                                model.eval(variables[name], model_completion=True), kind
                            )
                            for name, kind in contract.inputs.items()
                        }
                    except ValueError:
                        return "UNKNOWN", None
                    try:
                        return "DIFFERENT", {
                            "inputs": witness,
                            "original": evaluate(before, witness),
                            "mutant": evaluate(after, witness),
                        }
                    except (ValueError, RuntimeError):
                        return "UNKNOWN", None
                if result == z3.unknown:
                    unknown = True
    return ("UNKNOWN" if unknown else "EQUIVALENT"), None
