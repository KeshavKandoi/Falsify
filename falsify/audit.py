"""Reviewed-contract audit orchestration and replay."""

from __future__ import annotations

import ast
import asyncio
import os
import platform
import subprocess
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .contracts import EXCEPTION_RESULT, Clause, Contract, compile_contract, holds
from .execution import (
    DOCKER_STARTUP_SECONDS,
    SCALAR_RUNTIME_SECONDS,
    SEQUENCE_RUNTIME_SECONDS,
    bundled_fixture,
    execute,
)
from .inference import (
    OLLAMA_MODEL,
    PROVIDER_ERRORS,
    classify_requirement,
    lexical_candidates,
    semantic_rank,
)
from .investigation import History, Target, plan
from .model import paths_for
from .repository import Source, Symbol, discover, index, ingest
from .search import search
from .stateful import first_violation
from .store import digest, investigation_history, save


@dataclass(frozen=True)
class Config:
    strategy: str = "adaptive"
    max_examples: int = 100
    max_paths: int = 64
    timeout: float = 30
    offline: bool = True
    trusted_local: bool = False
    ollama: bool = False
    max_targets: int | None = None
    investigation: str = "hybrid"
    use_history: bool = True


def manifest(sources: list[Source]) -> dict[str, str]:
    return {source.path: source.digest for source in sources}


def regression(contract: Contract, clause: Clause, values: dict[str, Any], location: str) -> str:
    names = {**contract.inputs, "result": contract.result}
    if clause.exception:
        condition = clause.text.removeprefix("ValueError when ")
        return (
            "from importlib import import_module\n\nfrom falsify.contracts import predicate\n\n"
            f"# Requirement {clause.id} at {location}\n"
            "def test_reproduced_exception():\n"
            f"    function = import_module({contract.module!r}).{contract.function}\n"
            f"    inputs = {values!r}\n"
            "    raised = False\n"
            "    try:\n"
            "        function(**inputs)\n"
            "    except ValueError:\n"
            "        raised = True\n"
            f"    assert raised == predicate({condition!r}, {contract.inputs!r}).evaluate(inputs)\n"
        )
    if contract.sequence is not None:
        return (
            "from importlib import import_module\n\nfrom falsify.contracts import predicate\n\n"
            f"# Requirement {clause.id} at {location}\n"
            "def test_reproduced_sequence():\n"
            f"    function = import_module({contract.module!r}).{contract.function}\n"
            f"    invariant = predicate({clause.text!r}, {names!r})\n"
            f"    state = {contract.sequence.initial!r}\n"
            f"    for action in {values['steps']!r}:\n"
            f"        inputs = {{**action, {contract.sequence.state!r}: state}}\n"
            "        state = function(**inputs)\n"
            "        assert invariant.evaluate({**inputs, 'result': state})\n"
        )

    return (
        "from importlib import import_module\n\n"
        "from falsify.contracts import predicate\n\n\n"
        f"# Requirement {clause.id} at {location}\n"
        "def test_reproduced_contract():\n"
        f"    function = import_module({contract.module!r}).{contract.function}\n"
        f"    inputs = {values!r}\n"
        "    result = function(**inputs)\n"
        f"    invariant = predicate({clause.text!r}, {names!r})\n"
        "    assert invariant.evaluate({**inputs, 'result': result})\n"
    )


def observation(
    symbol: Symbol,
    contract: Contract,
    clause: Clause,
    inputs: dict[str, Any],
    timeout: float,
    trusted_local: bool,
) -> tuple[bool, Any]:
    if timeout <= 0:
        raise TimeoutError("No time remaining for replay")
    runtime = SEQUENCE_RUNTIME_SECONDS if contract.sequence is not None else SCALAR_RUNTIME_SECONDS
    # The isolated worker enforces its own runtime limit after Docker starts it.
    startup = 0 if trusted_local else DOCKER_STARTUP_SECONDS
    limit = min(timeout, runtime + startup)
    if contract.sequence is not None:
        steps = inputs["steps"]
        trace = execute(
            symbol,
            {},
            limit,
            trusted_local,
            sequence={**asdict(contract.sequence), "steps": steps},
        )
        if not isinstance(trace, list) or len(trace) != len(steps):
            raise ValueError("Invalid transition trace")
        violation = first_violation(contract, clause, steps, lambda i, _: trace[i])
        return violation is not None, trace
    if tuple(inputs) != tuple(contract.inputs):
        inputs = {name: inputs[name] for name in contract.inputs}
    if not all(item.expression.evaluate(inputs) for item in contract.domain):
        raise ValueError("Candidate outside contract domain")
    result = execute(symbol, inputs, limit, trusted_local)
    expected_type = {"int": int, "bool": bool, "str": str}[contract.result]
    if type(result) is not expected_type and result != EXCEPTION_RESULT:
        raise ValueError("Unexpected return type during replay")
    return not holds(clause, inputs, result), result


def run(
    root: Path,
    output: Path,
    config: Config,
    *,
    target_filter: str | None = None,
    contract_source: str | None = None,
    event_handler: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    publish = event_handler or (lambda _kind, _payload: None)
    root = root.resolve()
    if config.trusted_local and not bundled_fixture(root):
        raise ValueError(
            "Trusted-local execution is available only for bundled arithmetic fixtures"
        )
    started = time.monotonic()
    deadline = started + config.timeout
    sources = ingest(root)
    source_manifest = manifest(sources)
    specifications = discover(sources)
    if contract_source is not None:
        specifications = [item for item in specifications if item[0] == contract_source]
        if not specifications:
            raise ValueError(
                "--contracts must identify an indexed repository-relative contract file"
            )
    if len(specifications) > 128:
        raise ValueError("Contract discovery exceeded 128 documents or blocks")
    symbols, graph = index(sources)
    publish("repository.indexed", {"files": len(sources), "symbols": len(symbols)})
    report: dict[str, Any] = {
        "repository": str(root),
        "output": str(output.resolve()),
        "revision": digest(source_manifest),
        "manifest": source_manifest,
        "configuration": asdict(config),
        "requirements": [],
        "inference": [],
        "graph": {"symbols": len(symbols), "edges": graph.number_of_edges()},
        "environment": {"python": platform.python_version(), "platform": platform.system()},
    }
    rows = report["requirements"]
    cases = []
    jobs: list[tuple[int, Symbol, Contract, Clause, dict[str, Any]]] = []
    for source, line, raw in specifications:
        try:
            contract = compile_contract(raw, line)
        except ValueError as exc:
            rows.append(
                {
                    "source": source,
                    "line": line,
                    "status": "AMBIGUOUS_SPECIFICATION",
                    "reason": str(exc),
                }
            )
            continue
        target = f"{contract.module}.{contract.function}"
        publish("contract.compiled", {"target": target, "clauses": len(contract.ensures)})
        if target_filter is not None and target != target_filter:
            continue
        symbol = symbols.get(target)
        for clause in contract.ensures:
            row = {
                "id": clause.id,
                "source": source,
                "line": clause.line,
                "requirement": clause.text,
                "target": target,
            }
            rows.append(row)
            if symbol is None:
                row.update(status="UNSUPPORTED", reason="Expected exact standalone function")
                continue
            candidates = lexical_candidates(clause.text, target, symbols, graph)
            ranked = candidates
            if not config.offline and config.investigation != "lexical":
                try:
                    ranked, events = asyncio.run(
                        semantic_rank(
                            clause.text,
                            candidates,
                            symbols,
                            min(40, max(0, deadline - time.monotonic())),
                            extract_terms=False,
                        )
                    )
                    report["inference"].extend(events)
                    for event in events:
                        publish(f"sie.{event['capability']}.completed", event)
                except PROVIDER_ERRORS as exc:
                    report["inference"].append({"status": "ERROR", "kind": type(exc).__name__})
                    row.update(status="EXECUTION_ERROR", reason="SIE inference did not complete")
                    continue
            row.update(
                candidates=ranked,
                lexical_candidates=candidates,
                implementation=symbol.source.path,
                implementation_line=symbol.node.lineno,
            )
            priority = ranked.index(target) if target in ranked else len(ranked)
            jobs.append((priority, symbol, contract, clause, row))

    if len(rows) > 256:
        raise ValueError("Audit exceeded 256 requirements")
    history = (
        investigation_history(output, str(root), report["revision"]) if config.use_history else {}
    )
    grouped = defaultdict(list)
    for job in jobs:
        grouped[job[1].name].append(job)
    targets = [
        Target(
            group[0][1],
            frozenset(job[3].id for job in group),
            tuple(
                job[4]["lexical_candidates"].index(name) + 1
                if name in job[4]["lexical_candidates"]
                else len(job[4]["lexical_candidates"]) + 1
                for job in group
            ),
            tuple(job[0] + 1 for job in group),
            history.get(name, History()),
        )
        for name, group in grouped.items()
    ]
    order = plan(targets, config.investigation, config.max_targets)
    selected = {name: (number, reason) for number, (name, reason) in enumerate(order, 1)}
    report["investigation"] = [{"target": name, "selection": reason} for name, reason in order]
    feedback_by_target: dict[str, dict[str, int]] = defaultdict(dict)
    for _, symbol, contract, clause, row in sorted(
        jobs,
        key=lambda job: selected.get(job[1].name, (len(selected) + 1, ""))[0],
    ):
        if symbol.name not in selected:
            row.update(status="INCONCLUSIVE", reason="Ranked investigation target budget exhausted")
            continue
        row["investigation_order"], row["selection"] = selected[symbol.name]
        if time.monotonic() >= deadline:
            row.update(status="INCONCLUSIVE", reason="Audit budget exhausted")
            continue
        effective_paths = config.max_paths
        recovery: list[dict[str, Any]] = []
        path_error = None
        while True:
            try:
                paths = paths_for(symbol, contract, effective_paths)
                path_error = None
                break
            except (ValueError, TypeError, SyntaxError) as exc:
                path_error = str(exc)
            if (
                config.strategy != "adaptive"
                or "path budget" not in path_error
                or effective_paths != config.max_paths
                or effective_paths >= 256
                or time.monotonic() >= deadline
            ):
                break
            effective_paths = min(256, effective_paths * 2)
            recovery.append({"action": "retry_path_model", "max_paths": effective_paths})
        if path_error is not None:
            nearby = set(graph.predecessors(symbol.name)) | set(graph.successors(symbol.name))
            row.update(
                status="INCONCLUSIVE" if "path budget" in path_error else "UNSUPPORTED",
                reason=path_error,
                diagnostics={
                    "constructs": sorted(
                        {
                            type(node).__name__
                            for node in ast.walk(symbol.node)
                            if isinstance(node, (ast.stmt, ast.Call))
                        }
                    ),
                    "related_functions": sorted(nearby)[:8],
                    "recovery": recovery,
                },
            )
            continue
        category = None
        if config.ollama:
            inference_started = time.monotonic()
            model = os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
            try:
                category = classify_requirement(
                    clause.text, model, min(10, max(0.01, deadline - inference_started))
                )
                report["inference"].append(
                    {
                        "capability": "classify",
                        "provider": "ollama",
                        "model": model,
                        "category": category,
                        "seconds": time.monotonic() - inference_started,
                    }
                )
            except PROVIDER_ERRORS as exc:
                row.update(status="EXECUTION_ERROR", reason=f"Ollama: {type(exc).__name__}")
                continue
        feedback = feedback_by_target[symbol.name]
        row["strategy_feedback"] = dict(feedback) if config.strategy == "adaptive" else {}
        publish(
            "verification.started",
            {"target": symbol.name, "requirement": clause.id, "strategy": config.strategy},
        )
        outcome = search(
            symbol,
            contract,
            clause,
            paths,
            config.strategy,
            config.max_examples,
            deadline,
            category,
            feedback,
        )
        if (
            config.strategy == "adaptive"
            and outcome.status == "INCONCLUSIVE"
            and config.max_examples < 10000
            and deadline - time.monotonic() > 0.25
        ):
            alternate = "stateful" if contract.sequence else "property"
            larger = min(10000, config.max_examples * 2)
            recovery.append(
                {"action": "retry_bounded_search", "strategy": alternate, "max_examples": larger}
            )
            retry = search(symbol, contract, clause, paths, alternate, larger, deadline)
            outcome.events.extend(retry.events)
            if retry.inputs is not None:
                outcome.status, outcome.inputs = retry.status, retry.inputs
        row.update(
            status=outcome.status,
            events=outcome.events,
            symbolic_paths=len(paths),
            recovery=recovery,
        )
        for event in outcome.events:
            publish("verification.result", {"requirement": clause.id, **event})
        attempted = [event for event in outcome.events if event["strategy"] != "numeric_reduction"]
        for event in attempted:
            strategy = event["strategy"]
            status = event["status"]
            if status in {"INCONCLUSIVE", "NO_COUNTEREXAMPLE_FOUND"}:
                feedback[strategy] = max(-3, feedback.get(strategy, 0) - 1)
            elif status == "VERIFIED_WITHIN_MODEL":
                feedback[strategy] = min(3, feedback.get(strategy, 0) + 1)
        if outcome.inputs is None:
            continue
        try:
            results = [
                observation(
                    symbol,
                    contract,
                    clause,
                    outcome.inputs,
                    deadline - time.monotonic(),
                    config.trusted_local,
                )
                for _ in range(2)
            ]
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as exc:
            row.update(status="EXECUTION_ERROR", reason=str(exc))
            continue
        if not all(violation for violation, _ in results) or results[0] != results[1]:
            strategy = attempted[-1]["strategy"]
            feedback[strategy] = max(-3, feedback.get(strategy, 0) - 3)
            row.update(status="INCONCLUSIVE", reason="Independent executions did not agree")
            continue
        strategy = attempted[-1]["strategy"]
        feedback[strategy] = min(3, feedback.get(strategy, 0) + 2)
        case = {
            "repository": str(root),
            "revision": report["revision"],
            "source": row["source"],
            "line": clause.line,
            "requirement_id": clause.id,
            "requirement": clause.text,
            "target": row["target"],
            "implementation": symbol.source.path,
            "implementation_line": symbol.node.lineno,
            "inputs": outcome.inputs,
            "actual": results[0][1],
            "independent_runs": len(results),
            "environment": report["environment"],
            "max_paths": effective_paths,
            "regression": regression(
                contract, clause, outcome.inputs, f"{row['source']}:{clause.line}"
            ),
        }
        case_id = f"CASE-{digest(case)}"
        cases.append((case_id, case))
        publish("replay.completed", {"case": case_id, "target": symbol.name, "runs": len(results)})
        row.update(
            status="CONFIRMED_VIOLATION", case=case_id, inputs=outcome.inputs, actual=results[0][1]
        )

    report["seconds"] = time.monotonic() - started
    save(output, report, cases)
    for case_id, case in cases:
        artifacts = output / "cases" / case_id
        artifacts.mkdir(parents=True, exist_ok=True)
        (artifacts / "test_regression.py").write_text(case["regression"], encoding="utf-8")
    publish("report.generated", {"requirements": len(rows), "cases": len(cases)})
    return report


def replay(case: dict[str, Any], trusted_local: bool) -> Any:
    root = Path(case["repository"])
    if trusted_local and not bundled_fixture(root):
        raise ValueError(
            "Trusted-local execution is available only for bundled arithmetic fixtures"
        )
    sources = ingest(root)
    if digest(manifest(sources)) != case["revision"]:
        raise ValueError("Repository revision changed since the audit")
    symbols, _ = index(sources)
    symbol = symbols[case["target"]]
    for source, line, raw in discover(sources):
        if source != case["source"]:
            continue
        contract = compile_contract(raw, line)
        if f"{contract.module}.{contract.function}" != case["target"]:
            continue
        for clause in contract.ensures:
            if clause.id == case["requirement_id"] and clause.line == case["line"]:
                paths_for(symbol, contract, case["max_paths"])
                replay_budget = (
                    SCALAR_RUNTIME_SECONDS
                    if trusted_local
                    else SEQUENCE_RUNTIME_SECONDS + DOCKER_STARTUP_SECONDS
                )
                violation, result = observation(
                    symbol, contract, clause, case["inputs"], replay_budget, trusted_local
                )
                if violation and type(result) is type(case["actual"]) and result == case["actual"]:
                    return result
                raise ValueError("Recorded failure did not reproduce")
    raise ValueError("Recorded contract cannot be located")
