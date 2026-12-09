"""Symbolic paths for a restricted subset of standalone Python functions."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Any

import z3

from .contracts import EXCEPTION_RESULT, Contract, Kind, lower, symbolic_string
from .repository import Symbol


@dataclass
class Path:
    values: dict[str, Any]
    kinds: dict[str, Kind]
    conditions: tuple[Any, ...] = ()
    result: Any = None


def inputs_for(contract: Contract) -> dict[str, Any]:
    constructors = {"int": z3.Int, "bool": z3.Bool, "str": z3.String}
    return {name: constructors[kind](name) for name, kind in contract.inputs.items()}


def paths_for(symbol: Symbol, contract: Contract, max_paths: int) -> list[Path]:
    function = symbol.node
    module = ast.parse(symbol.source.text)
    compile(module, symbol.source.path, "exec")
    if any(
        not isinstance(stmt, ast.FunctionDef)
        and not (
            index == 0
            and isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        )
        for index, stmt in enumerate(module.body)
    ):
        raise ValueError("Only standalone function modules are supported")
    args = function.args
    if (
        function.decorator_list
        or function.type_params
        or args.defaults
        or args.kw_defaults
        or args.posonlyargs
        or args.kwonlyargs
        or args.vararg
        or args.kwarg
        or [arg.arg for arg in args.args] != list(contract.inputs)
        or sum(1 for _ in ast.walk(function)) > 400
    ):
        raise ValueError("Unsupported signature, decorator or function size")
    for annotation in [function.returns, *(arg.annotation for arg in args.args)]:
        if annotation is not None and (
            not isinstance(annotation, ast.Name) or annotation.id not in {"int", "str", "bool"}
        ):
            raise ValueError("Unsupported annotation")

    allowed_calls = set()
    if any(clause.exception for clause in contract.ensures):
        if "ValueError" in contract.inputs or any(
            isinstance(item, ast.Name)
            and isinstance(item.ctx, ast.Store)
            and item.id == "ValueError"
            for item in ast.walk(function)
        ):
            raise ValueError("ValueError cannot be rebound in exception contracts")
        for item in ast.walk(function):
            if not isinstance(item, ast.Raise):
                continue
            match item.exc:
                case ast.Name(id="ValueError") if item.cause is None:
                    continue
                case ast.Call(func=ast.Name(id="ValueError"), args=exception_args, keywords=[]) if (
                    item.cause is None
                    and len(exception_args) <= 1
                    and all(
                        isinstance(arg, ast.Constant)
                        and isinstance(arg.value, str)
                        and len(arg.value) <= 128
                        for arg in exception_args
                    )
                ):
                    allowed_calls.add(item.exc)
                case _:
                    raise ValueError("Only a literal ValueError raise is supported")

    generated = 1

    def walk(body: list[ast.stmt], path: Path) -> list[Path]:
        nonlocal generated
        for index, stmt in enumerate(body):
            match stmt:
                case ast.Assign(targets=[ast.Name(id=name)], value=value):
                    expr = lower(value, path.kinds)
                    path = Path(
                        path.values | {name: expr.evaluate(path.values, True)},
                        path.kinds | {name: expr.kind},
                        path.conditions,
                    )
                case ast.Return(value=value) if value is not None:
                    expr = lower(value, path.kinds)
                    if expr.kind != contract.result:
                        raise ValueError("Return expression conflicts with contract result type")
                    return [
                        Path(
                            path.values,
                            path.kinds,
                            path.conditions,
                            expr.evaluate(path.values, True),
                        )
                    ]
                case ast.Raise() if any(clause.exception for clause in contract.ensures):
                    return [Path(path.values, path.kinds, path.conditions, EXCEPTION_RESULT)]
                case ast.If(test=test, body=yes, orelse=no):
                    expr = lower(test, path.kinds)
                    if expr.kind != "bool":
                        raise ValueError("Branch predicate must be boolean")
                    condition = expr.evaluate(path.values, True)
                    generated += 1
                    if generated > max_paths:
                        raise ValueError("Symbolic path budget exceeded")
                    remainder = body[index + 1 :]
                    return walk(
                        yes + remainder,
                        Path(path.values, path.kinds, (*path.conditions, condition)),
                    ) + walk(
                        no + remainder,
                        Path(path.values, path.kinds, (*path.conditions, z3.Not(condition))),
                    )
                case ast.Expr(value=ast.Constant(value=value)) if index == 0 and isinstance(
                    value, str
                ):
                    continue
                case ast.Pass():
                    continue
                case _:
                    raise ValueError(f"Unsupported statement: {type(stmt).__name__}")
        raise ValueError("All paths must return explicitly")

    # Validate unreachable code too before any independent interpreter runs the definition.
    for stmt in ast.walk(function):
        if (
            isinstance(stmt, ast.stmt)
            and stmt is not function
            and not isinstance(
                stmt, (ast.Assign, ast.Return, ast.If, ast.Expr, ast.Pass, ast.Raise)
            )
        ):
            raise ValueError(f"Unsupported statement: {type(stmt).__name__}")
        if (
            isinstance(stmt, ast.expr)
            and stmt not in allowed_calls
            and not isinstance(
                stmt, (ast.Constant, ast.Name, ast.UnaryOp, ast.BoolOp, ast.BinOp, ast.Compare)
            )
        ):
            raise TypeError(f"Unsupported expression: {type(stmt).__name__}")
    return walk(function.body, Path(inputs_for(contract), contract.inputs))


def concrete_value(value: Any, kind: Kind) -> int | bool | str:
    if kind == "int":
        return int(value.as_long())
    if kind == "bool":
        return z3.is_true(value)
    text = re.sub(
        r"\\u\{([0-9a-fA-F]+)\}",
        lambda match: chr(int(match[1], 16)),
        value.as_string(),
    )
    if not text.isascii() or not z3.is_true(z3.simplify(symbolic_string(text) == value)):
        raise ValueError("Model string outside concrete replay subset")
    return text
