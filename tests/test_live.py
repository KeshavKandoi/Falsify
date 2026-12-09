"""Opt-in integration checks against live local services."""

import asyncio
import os

import pytest

from falsify.audit import Config, run
from falsify.execution import FIXTURES
from falsify.inference import OLLAMA_MODEL, propose_contracts, semantic_rank
from falsify.repository import index, ingest


@pytest.mark.skipif(os.getenv("FALSIFY_LIVE_SIE") != "1", reason="Requires live SIE models")
def test_live_embedding_and_reranking():
    symbols, _ = index(ingest(FIXTURES / "wallet"))
    ranked, requests = asyncio.run(
        semantic_rank(
            "Preserve balance after an invalid withdrawal",
            list(symbols),
            symbols,
            40,
            extract_terms=False,
        )
    )
    assert set(ranked) == set(symbols)
    assert [request["capability"] for request in requests] == ["encode", "score"]
    assert all(request["seconds"] > 0 for request in requests)
    assert set(requests[1]["scores"]) == set(symbols)


@pytest.mark.skipif(os.getenv("FALSIFY_LIVE_OLLAMA") != "1", reason="Requires local Qwen model")
def test_live_ollama_drafts_a_compilable_contract():
    text = "A negative withdrawal amount must leave the balance unchanged."
    proposal = propose_contracts(
        text,
        ["wallet.withdraw(balance: int, amount: int) -> int"],
        OLLAMA_MODEL,
    )
    assert proposal["requirement"] == text
    assert proposal["approved"] is False


@pytest.mark.skipif(os.getenv("FALSIFY_LIVE_DOCKER") != "1", reason="Requires Docker image")
def test_docker_replays_stateful_counterexamples(tmp_path):
    root = FIXTURES / "suite" / "development" / "payment_capture"
    report = run(root, tmp_path, Config())
    row = next(row for row in report["requirements"] if row["status"] == "CONFIRMED_VIOLATION")
    assert row["actual"] == [1, 2]
