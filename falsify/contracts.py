"""Typed contract expressions shared by concrete and symbolic evaluation."""

from __future__ import annotations

import ast
import operator
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, cast

import z3

Kind = Literal["int", "bool", "str"]
KINDS: dict[type, Kind] = {int: "int", bool: "bool", str: "str"}
ARITHMETIC = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}
COMPARISONS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


@dataclass(frozen=True)
class Expr:
    op: str
    kind: Kind
    children: tuple[Expr, ...] = ()
    value: int | bool | str | None = None

    def evaluate(self, values: Mapping[str, Any], symbolic: bool = False) -> Any:
        match self.op:
            case "name":
                return values[str(self.value)]
            case "literal":
                return self.value
            case "not":
                value = self.children[0].evaluate(values, symbolic)
                return z3.Not(value) if symbolic else not value
            case "neg":
                return -self.children[0].evaluate(values, symbolic)
            case "and" | "or" | "implies":
                args = [child.evaluate(values, symbolic) for child in self.children]
                if symbolic:
                    return {"and": z3.And, "or": z3.Or, "implies": z3.Implies}[self.op](*args)
                if self.op == "implies":
                    return not args[0] or args[1]
                return all(args) if self.op == "and" else any(args)
            case _:
                left, right = (child.evaluate(values, symbolic) for child in self.children)
                if symbolic and self.children[0].kind == "str":
                    left, right = [
                        symbolic_string(value) if isinstance(value, str) else value
                        for value in (left, right)
                    ]
                elif symbolic and self.children[0].kind == "int":
                    left, right = [
                        z3.IntVal(value) if type(value) is int else value for value in (left, right)
                    ]
                return OPERATORS[self.op](left, right)


def symbolic_string(value: str) -> Any:
    # Z3 interprets Unicode escapes in StringVal, including literal backslashes.
    return z3.StringVal(value.replace("\\", r"\u{5c}"))


OPERATORS = {cls.__name__: fn for cls, fn in (ARITHMETIC | COMPARISONS).items()}


def lower(node: ast.expr, names: Mapping[str, Kind]) -> Expr:
    match node:
        case ast.Constant(value=value) if type(value) in KINDS:
            if (type(value) is int and value.bit_length() > 64) or (
                isinstance(value, str) and (len(value) > 128 or not value.isascii())
            ):
                raise ValueError("Literal outside supported bounds")
            return Expr("literal", KINDS[type(value)], value=cast(int | bool | str, value))
        case ast.Name(id=name) if name in names:
            return Expr("name", names[name], value=name)
        case ast.UnaryOp(op=ast.Not(), operand=operand):
            child = lower(operand, names)
            if child.kind == "bool":
                return Expr("not", "bool", (child,))
        case ast.UnaryOp(op=ast.USub(), operand=operand):
            child = lower(operand, names)
            if child.kind == "int":
                return Expr("neg", "int", (child,))
        case ast.BoolOp(op=op, values=values):
            children = tuple(lower(value, names) for value in values)
            if all(child.kind == "bool" for child in children):
                return Expr("and" if isinstance(op, ast.And) else "or", "bool", children)
        case ast.BinOp(left=left, op=op, right=right) if type(op) in ARITHMETIC:
            lhs, rhs = lower(left, names), lower(right, names)
            if lhs.kind == rhs.kind == "int" and (
                not isinstance(op, ast.Mult) or "literal" in (lhs.op, rhs.op)
            ):
                return Expr(type(op).__name__, "int", (lhs, rhs))
        case ast.Compare(left=left, ops=[op], comparators=[right]) if type(op) in COMPARISONS:
            lhs, rhs = lower(left, names), lower(right, names)
            if lhs.kind == rhs.kind and (lhs.kind == "int" or isinstance(op, (ast.Eq, ast.NotEq))):
                return Expr(type(op).__name__, "bool", (lhs, rhs))
    raise ValueError(f"Unsupported or ill-typed expression: {ast.unparse(node)}")


def predicate(source: str, names: Mapping[str, Kind]) -> Expr:
    # Python's tokenizer distinguishes the DSL keyword from strings and comments.
    import io
    import tokenize

    if len(source) > 512:
        raise ValueError("Expression exceeds 512 characters")
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
        implications = [
            token.start[1]
            for token in tokens
            if token.type == tokenize.NAME and token.string == "implies"
        ]
        if implications:
            if len(implications) != 1:
                raise ValueError("Use one implication per clause")
            position = implications[0]
            return Expr(
                "implies",
                "bool",
                (
                    predicate(source[:position].strip(), names),
                    predicate(source[position + 7 :].strip(), names),
                ),
            )
        tree = ast.parse(source, mode="eval")
        expr = lower(tree.body, names)
    except (SyntaxError, tokenize.TokenError) as exc:
        raise ValueError(f"Invalid predicate: {source}") from exc
    if expr.kind != "bool":
        raise ValueError("Contract clauses must be boolean")
    return expr


@dataclass(frozen=True)
class Clause:
    id: str
    text: str
    line: int
    expression: Expr
    exception: bool = False


@dataclass(frozen=True)
class Sequence:
    state: str
    initial: int | bool | str


@dataclass(frozen=True)
class Contract:
    module: str
    function: str
    inputs: dict[str, Kind]
    result: Kind
    domain: tuple[Clause, ...]
    ensures: tuple[Clause, ...]
    sequence: Sequence | None = None


def compile_contract(source: str, start_line: int = 1) -> Contract:
    import hashlib
    import keyword

    lines = source.splitlines()
    if not lines or len(source) > 8192:
        raise ValueError("Expected a contract of at most 8192 characters")
    identifier = r"[A-Za-z][A-Za-z0-9_]*"
    match = re.fullmatch(rf"contract ((?:{identifier}\.)+)({identifier})\s*:", lines[0].strip())
    if match is None:
        raise ValueError("Expected 'contract module.function:'")
    inputs: dict[str, Kind] = {}
    declarations: list[tuple[str, str, int]] = []
    result: Kind | None = None
    sequence: Sequence | None = None
    for line, raw in enumerate(lines[1:], start_line + 1):
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        command, _, body = raw.partition(" ")
        if command == "input":
            name, _, kind = map(str.strip, body.partition(":"))
            if (
                not re.fullmatch(identifier, name)
                or keyword.iskeyword(name)
                or name in inputs
                or name in {"result", "implies"}
                or len(inputs) >= 8
            ):
                raise ValueError(f"Invalid input at line {line}")
            inputs[name] = parse_kind(kind)
        elif command == "result" and result is None:
            result = parse_kind(body)
        elif command == "sequence" and sequence is None:
            state, separator, literal = map(str.strip, body.partition("="))
            if not separator or not re.fullmatch(identifier, state) or len(literal) > 256:
                raise ValueError(f"Invalid sequence declaration at line {line}")
            try:
                initial = ast.literal_eval(literal)
            except (ValueError, SyntaxError) as exc:
                raise ValueError(f"Expected literal initial state at line {line}") from exc
            if (
                type(initial) not in KINDS
                or (isinstance(initial, str) and (len(initial) > 128 or not initial.isascii()))
                or (type(initial) is int and initial.bit_length() > 64)
            ):
                raise ValueError(f"Invalid initial state at line {line}")
            sequence = Sequence(state, initial)
        elif command in {"domain", "ensures", "raises"}:
            declarations.append((command, body, line))
        else:
            raise ValueError(f"Unknown clause at line {line}")
    if result is None:
        raise ValueError("Declare the return type with 'result int', 'result bool' or 'result str'")
    if sequence is not None and (
        sequence.state not in inputs
        or inputs[sequence.state] != result
        or KINDS[type(sequence.initial)] != result
    ):
        raise ValueError("Sequence state input, initial state and result types must match")
    domain: list[Clause] = []
    ensures: list[Clause] = []
    for command, body, line in declarations:
        if command == "raises":
            if sequence is not None or not body.startswith("ValueError when "):
                raise ValueError("Only non-sequence 'raises ValueError when ...' is supported")
            expression = predicate(body.removeprefix("ValueError when "), inputs)
        else:
            names = inputs if command == "domain" else inputs | {"result": result}
            expression = predicate(body, names)
        fingerprint = f"{lines[0].strip()}:{command}:{body}"
        clause = Clause(
            hashlib.sha256(fingerprint.encode()).hexdigest()[:16],
            body,
            line,
            expression,
            command == "raises",
        )
        (domain if command == "domain" else ensures).append(clause)
    if not ensures:
        raise ValueError("Expected at least one ensures clause")
    return Contract(
        match[1][:-1], match[2], inputs, result, tuple(domain), tuple(ensures), sequence
    )


def parse_kind(kind: str) -> Kind:
    if kind == "int" or kind == "bool" or kind == "str":
        return cast(Kind, kind)
    raise ValueError(f"Unsupported type: {kind}")


EXCEPTION_RESULT = {"exception": "ValueError"}


def holds(clause: Clause, inputs: Mapping[str, Any], result: Any, symbolic: bool = False) -> Any:
    if clause.exception:
        return clause.expression.evaluate(inputs, symbolic) == isinstance(result, dict)
    if isinstance(result, dict):
        return False
    return clause.expression.evaluate({**inputs, "result": result}, symbolic)
