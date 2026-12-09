"""Paired evaluations with ground-truth labels confined to the benchmark scorer."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

import networkx as nx

from .audit import Config, replay, run
from .execution import FIXTURES
from .inference import (
    OLLAMA_MODEL,
    PROVIDER_ERRORS,
    lexical_candidates,
    review_functions,
    semantic_rank,
)
from .mutation import check_mutants
from .repository import Symbol, index, ingest
from .store import load

TRUTH_FILE = Path(__file__).with_name("benchmark_truth.json")


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def classification(actual: set[str], predicted: set[str], known: set[str]) -> dict[str, Any]:
    tp = len(actual & predicted)
    fp = len(predicted - actual)
    return {
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": len(actual - predicted),
        "precision": ratio(tp, len(predicted)),
        "recall": ratio(tp, len(actual)),
        "false_positive_rate": ratio(fp, len(known - actual)),
    }


def verification(fixtures: list[dict[str, Any]], directory: Path, strategy: str) -> dict[str, Any]:
    actual: set[str] = set()
    known: set[str] = set()
    predicted: set[str] = set()
    attempted = reproduced = unsupported = 0
    strategies: dict[str, int] = {}
    started = time.monotonic()
    for fixture in fixtures:
        root = FIXTURES / "suite" / fixture["split"] / fixture["fixture"]
        output = directory / fixture["fixture"]
        record = run(root, output, Config(strategy=strategy, trusted_local=True, max_examples=180))
        for row in record["requirements"]:
            unsupported += row["status"] == "UNSUPPORTED"
            for event in row.get("events", []):
                tool = event["strategy"]
                strategies[tool] = strategies.get(tool, 0) + 1
            if row["status"] == "CONFIRMED_VIOLATION":
                predicted.add(row["target"])
                attempted += 1
                try:
                    case = load(output, row["case"])
                    replay(case, True)
                except (ValueError, RuntimeError, OSError):
                    pass
                else:
                    reproduced += 1
        known.update(fixture["implementations"])
        actual.update(name for name, fault in fixture["implementations"].items() if fault)
    return {
        **classification(actual, predicted, known),
        "replay_attempts": attempted,
        "reproduced": reproduced,
        "reproduction_rate": ratio(reproduced, attempted),
        "unsupported_requirements": unsupported,
        "strategies": strategies,
        "seconds": time.monotonic() - started,
    }


def rank_metrics(queries: list[tuple[list[str], set[str]]]) -> dict[str, Any]:
    covered = reciprocal_rank = 0.0
    for ranking, relevant in queries:
        covered += len(set(ranking[:5]) & relevant) / len(relevant)
        ranks = [position for position, name in enumerate(ranking, 1) if name in relevant]
        reciprocal_rank += 1 / min(ranks) if ranks else 0
    return {
        "queries": len(queries),
        "recall_at_5": covered / len(queries),
        "mrr_at_6": reciprocal_rank / len(queries),
    }


async def retrieval(fixtures: list[dict[str, Any]], sie: bool) -> dict[str, Any]:
    symbols: dict[str, Symbol] = {}
    graph: nx.DiGraph[str] = nx.DiGraph()
    for fixture in fixtures:
        root = FIXTURES / "suite" / fixture["split"] / fixture["fixture"]
        entries, edges = index(ingest(root))
        symbols.update(entries)
        graph.update(edges)
    rankings: dict[str, list[tuple[list[str], set[str]]]] = {
        "lexical": [],
        "lexical_with_graph": [],
    }
    if sie:
        rankings.update(sie_embeddings=[], sie_reranked=[])
    events: list[dict[str, Any]] = []
    failures = []
    lexical_seconds = graph_seconds = 0.0
    for fixture in fixtures:
        # Ranking receives a prose query and a split-wide corpus. Relevance is scored afterwards.
        query = fixture["query"]
        relevant = set(fixture["implementations"])
        started = time.monotonic()
        candidates = lexical_candidates(query, "", symbols, nx.DiGraph())
        lexical_seconds += time.monotonic() - started
        rankings["lexical"].append((candidates[:6], relevant))
        started = time.monotonic()
        graph_candidates = lexical_candidates(query, "", symbols, graph)
        graph_seconds += time.monotonic() - started
        rankings["lexical_with_graph"].append((graph_candidates[:6], relevant))
        if sie:
            try:
                order, calls = await semantic_rank(
                    query,
                    candidates,
                    symbols,
                    45,
                    extract_terms=False,
                )
            except PROVIDER_ERRORS as exc:
                failures.append({"fixture": fixture["fixture"], "error": type(exc).__name__})
                continue
            rankings["sie_embeddings"].append((calls[-1]["before"], relevant))
            rankings["sie_reranked"].append((order, relevant))
            events.extend({"query": query, **call} for call in calls)
    timings = {"lexical": lexical_seconds, "lexical_with_graph": graph_seconds}
    if sie:
        timings.update(
            sie_embeddings=sum(
                event["seconds"] for event in events if event["capability"] == "encode"
            ),
            sie_reranked=sum(event["seconds"] for event in events),
        )
    return {
        "metrics": {mode: rank_metrics(values) for mode, values in rankings.items() if values},
        "requests": events,
        "failures": failures,
        "seconds": timings,
    }


def local_review(fixtures: list[dict[str, Any]]) -> dict[str, Any]:
    actual: set[str] = set()
    known: set[str] = set()
    predicted: set[str] = set()
    requests = []
    failures = []
    model = os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
    started = time.monotonic()
    for fixture in fixtures:
        symbols, _ = index(ingest(FIXTURES / "suite" / fixture["split"] / fixture["fixture"]))
        try:
            event = review_functions(
                fixture["query"], {name: item.body for name, item in symbols.items()}, model
            )
        except PROVIDER_ERRORS as exc:
            failures.append({"fixture": fixture["fixture"], "error": type(exc).__name__})
            continue
        requests.append(event)
        known.update(fixture["implementations"])
        actual.update(name for name, fault in fixture["implementations"].items() if fault)
        predicted.update(event["findings"])
    return {
        **classification(actual, predicted, known),
        "requests": requests,
        "failures": failures,
        "seconds": time.monotonic() - started,
    }


def budgeted_investigations(fixtures: list[dict[str, Any]], sie: bool) -> dict[str, Any]:
    """Two rounds of one target per fixture, with fresh history for each policy."""
    results = {}
    for policy in ("lexical", "semantic", "hybrid"):
        if policy == "semantic" and not sie:
            continue
        with tempfile.TemporaryDirectory(prefix="falsify-investigation-benchmark-") as directory:
            records = []
            defects: set[str] = set()
            selected: set[str] = set()
            started = time.monotonic()
            for round_number in (1, 2):
                for fixture in fixtures:
                    root = FIXTURES / "suite" / fixture["split"] / fixture["fixture"]
                    report = run(
                        root,
                        Path(directory) / fixture["fixture"],
                        Config(
                            offline=not sie, trusted_local=True, max_targets=1, investigation=policy
                        ),
                    )
                    used = report["investigation"]
                    selected.update(item["target"] for item in used)
                    confirmed = {
                        row["target"]
                        for row in report["requirements"]
                        if row["status"] == "CONFIRMED_VIOLATION"
                    }
                    defects.update(confirmed)
                    records.append(
                        {
                            "round": round_number,
                            "fixture": fixture["fixture"],
                            "targets": used,
                            "confirmed": sorted(confirmed),
                            "inference_errors": sum(
                                event.get("status") == "ERROR" for event in report["inference"]
                            ),
                        }
                    )
            actual = {
                name
                for fixture in fixtures
                for name, fault in fixture["implementations"].items()
                if fault
            }
            results[policy] = {
                "slots_per_round": len(fixtures),
                "rounds": 2,
                "used_slots": sum(len(record["targets"]) for record in records),
                "distinct_targets": len(selected),
                "first_round_defects": len(
                    {
                        name
                        for record in records
                        if record["round"] == 1
                        for name in record["confirmed"]
                        if name in actual
                    }
                ),
                "defects_found": len(defects & actual),
                "false_positives": len(defects - actual),
                "seconds": time.monotonic() - started,
                "investigations": records,
            }
    return results


def measure(
    output: Path,
    *,
    sie: bool = False,
    ollama: bool = False,
    mutation: bool = False,
) -> dict[str, Any]:
    fixtures = json.loads(TRUTH_FILE.read_text(encoding="utf-8"))
    result: dict[str, Any] = {
        "fixtures": len(fixtures),
        "implementations": 2 * len(fixtures),
        "splits": {},
        "not_executed": [],
    }
    for split in ("development", "heldout"):
        subset = [fixture for fixture in fixtures if fixture["split"] == split]
        result["splits"][split] = {
            "verification": {
                strategy: verification(subset, output / "benchmark" / strategy / split, strategy)
                for strategy in ("symbolic", "fixed", "adaptive")
            },
            "retrieval": asyncio.run(retrieval(subset, sie)),
        }
        if split == "heldout":
            result["splits"][split]["budgeted_investigation"] = budgeted_investigations(subset, sie)
        if ollama:
            result["splits"][split]["local_llm_review"] = local_review(subset)
    if mutation:
        result["mutation"] = check_mutants(
            FIXTURES / "wallet", output / "benchmark" / "mutation", 5, 60
        )
    for enabled, label in [
        (sie, "live SIE retrieval"),
        (ollama, "live local LLM review"),
        (mutation, "mutation"),
    ]:
        if not enabled:
            result["not_executed"].append(label)
    return result
