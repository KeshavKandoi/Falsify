"""Requirement-aware single-site mutations for the pure-function model."""

from __future__ import annotations

import ast
import copy
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .audit import Config, run
from .repository import Symbol, index, ingest
from .store import digest

OPERATORS: dict[type, type] = {
    ast.Lt: ast.LtE,
    ast.LtE: ast.Lt,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
}


@dataclass(frozen=True)
class Mutation:
    line: int
    operator: str
    before: str
    after: str
    source: str


def mutations(symbol: Symbol) -> list[Mutation]:
    tree = ast.parse(symbol.source.text)
    function_index = next(
        i
        for i, stmt in enumerate(tree.body)
        if isinstance(stmt, ast.FunctionDef) and stmt.lineno == symbol.node.lineno
    )
    body = list(ast.walk(tree.body[function_index]))
    generated = []
    for position, original in enumerate(body):
        target_tree = copy.deepcopy(tree)
        node = list(ast.walk(target_tree.body[function_index]))[position]
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in OPERATORS:
            operator = OPERATORS[type(node.ops[0])]
            node.ops = [operator()]
        elif isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            operator = OPERATORS[type(node.op)]
            node.op = operator()
        elif isinstance(node, ast.If):
            operator = ast.Not
            node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
        elif (
            isinstance(node, ast.Constant)
            and type(node.value) is int
            and node.value.bit_length() < 64
        ):
            operator = ast.Constant
            node.value += 1
        else:
            continue
        generated.append(
            Mutation(
                node.lineno,
                operator.__name__,
                ast.unparse(original),
                ast.unparse(node),
                ast.unparse(target_tree) + "\n",
            )
        )
    return generated


def check_mutants(
    root: Path,
    output: Path,
    maximum: int,
    timeout: float,
    target: str | None = None,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    sources = ingest(root.resolve())
    symbols, _ = index(sources)
    if target is not None and target not in symbols:
        raise ValueError("Mutation target must match an indexed function")
    baseline = run(
        root,
        output / "baseline",
        Config(strategy="fixed", timeout=timeout / 3),
        target_filter=target,
    )
    eligible: dict[str, list[str]] = {}
    accepted = {"VERIFIED_WITHIN_MODEL", "NO_COUNTEREXAMPLE_FOUND"}
    for row in baseline["requirements"]:
        if row["status"] in accepted:
            eligible.setdefault(row["target"], []).append(row["id"])
    # Exclude targets with any failing, ambiguous, or unsupported baseline requirement.
    for row in baseline["requirements"]:
        if row["status"] not in accepted:
            eligible.pop(row.get("target"), None)
    results: list[dict[str, Any]] = []
    result: dict[str, Any] = {
        "baseline_revision": baseline["revision"],
        "eligible": sorted(eligible),
        "mutants": results,
    }
    for symbol_name, requirements in eligible.items():
        symbol = symbols[symbol_name]
        for mutation in mutations(symbol):
            remaining = deadline - time.monotonic()
            if len(results) >= maximum or remaining < 0.5:
                break
            identity = {
                "revision": baseline["revision"],
                "target": symbol_name,
                "line": mutation.line,
                "operator": mutation.operator,
                "source_hash": digest(mutation.source),
            }
            mutant_id = f"MUTANT-{digest(identity)[:24]}"
            with tempfile.TemporaryDirectory(prefix="falsify-mutant-") as directory:
                workspace = Path(directory) / "target"
                for source in sources:
                    destination = workspace / source.path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    text = mutation.source if source.path == symbol.source.path else source.text
                    destination.write_text(text, encoding="utf-8")
                record = run(
                    workspace,
                    Path(directory) / "evidence",
                    Config(strategy="fixed", timeout=min(remaining, 15)),
                    target_filter=symbol_name,
                )
            statuses = {
                row["status"]
                for row in record["requirements"]
                if row.get("id") in requirements and row.get("target") == symbol_name
            }
            if "CONFIRMED_VIOLATION" in statuses:
                status = "KILLED"
            elif statuses and statuses <= accepted:
                status = "SURVIVED"
            elif "INCONCLUSIVE" in statuses:
                status = "INCONCLUSIVE"
            elif "EXECUTION_ERROR" in statuses:
                status = "EXECUTION_ERROR"
            else:
                status = "INVALID"
            results.append(
                {
                    **identity,
                    "id": mutant_id,
                    "file": symbol.source.path,
                    "before": mutation.before,
                    "after": mutation.after,
                    "requirements": requirements,
                    "status": status,
                    "bounded": "NO_COUNTEREXAMPLE_FOUND" in statuses,
                }
            )
    killed = sum(row["status"] == "KILLED" for row in results)
    denominator = sum(row["status"] in {"KILLED", "SURVIVED"} for row in results)
    result.update(
        killed=killed,
        denominator=denominator,
        excluded=len(results) - denominator,
        mutation_score=killed / denominator if denominator else None,
    )
    return result
