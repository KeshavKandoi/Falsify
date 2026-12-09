import asyncio

import pytest

from falsify import inference
from falsify.execution import FIXTURES
from falsify.repository import index, ingest


def test_declared_sie_calls_affect_candidate_order(monkeypatch):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("sie_sdk")
    symbols, graph = index(ingest(FIXTURES / "wallet"))
    target = "wallet.withdraw"
    candidates = inference.lexical_candidates(
        "amount must preserve balance", target, symbols, graph
    )
    assert candidates[0] == target

    class MockSIE:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exception):
            return None

        async def extract(self, model, question, *, labels, **options):
            assert model == inference.EXTRACT
            assert labels and question["text"]
            return {"entities": [{"text": "preserve balance"}]}

        async def encode(self, model, items, **options):
            assert model == inference.EMBED
            assert len(items) == 3
            return [{"dense": numpy.array([1.0, 0.0])} for _ in items]

        async def score(self, model, question, items, **options):
            assert model == inference.RERANK
            assert question["text"].endswith("preserve balance")
            return {
                "scores": [
                    {"item_id": item["id"], "rank": rank, "score": 1.0}
                    for rank, item in enumerate(reversed(items))
                ]
            }

    monkeypatch.setattr(inference, "sie_client", lambda timeout: MockSIE())
    order, events = asyncio.run(inference.semantic_rank("preserve balance", candidates, symbols, 2))
    assert order == list(reversed(candidates))
    assert [event["capability"] for event in events] == ["extract", "encode", "score"]


def test_unsafe_ollama_draft_is_rejected(tmp_path, monkeypatch):
    import json

    import httpx

    requirement = "An invalid withdrawal must preserve the balance."
    draft = {
        "requirement": requirement,
        "target": "wallet.withdraw",
        "domain": [],
        "ensures": ["__import__('os').system('false') == 0"],
    }

    def generated(url, **kwargs):
        request = httpx.Request("POST", url)
        return httpx.Response(
            200,
            request=request,
            json={
                "response": json.dumps(draft),
            },
        )

    monkeypatch.setattr(inference.httpx, "post", generated)
    reviewed = tmp_path / "wallet.contract"
    reviewed.write_text("reviewed content")
    with pytest.raises(ValueError, match="Unsupported"):
        inference.propose_contracts(
            requirement, ["wallet.withdraw(amount: int) -> int"], inference.OLLAMA_MODEL
        )
    assert reviewed.read_text() == "reviewed content"
