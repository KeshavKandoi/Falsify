"""Discovery of prose requirements for explicit human review."""

from __future__ import annotations

import asyncio
import re
from dataclasses import asdict, dataclass
from typing import Any

from .inference import models, sie_client
from .repository import Source
from .store import digest

MODAL = re.compile(r"\b(must|shall|required to|never|always)\b", re.IGNORECASE)
LIMIT = 40


@dataclass(frozen=True)
class Proposal:
    id: str
    source: str
    line: int
    text: str
    status: str = "UNVERIFIED"
    approved: bool = False


def prose_requirements(sources: list[Source]) -> list[Proposal]:
    proposals = []
    for source in sources:
        if not source.path.endswith(".md"):
            continue
        fenced = False
        for line, raw in enumerate(source.text.splitlines(), 1):
            text = raw.strip()
            if text.startswith(("```", "~~~")):
                fenced = not fenced
            elif not fenced and len(text) <= 1200 and MODAL.search(text):
                key = digest((source.path, text))[:16]
                proposals.append(Proposal(key, source.path, line, text))
                if len(proposals) >= LIMIT:
                    return proposals
    return proposals


async def enrich(proposals: list[Proposal], timeout: float = 15) -> list[dict[str, Any]]:
    from sie_sdk.types import Item

    if not proposals:
        return []
    model = models()["extract"]
    items = [Item(text=proposal.text) for proposal in proposals]
    async with asyncio.timeout(timeout), sie_client(timeout) as client:
        extracted = await client.extract(
            model,
            items,
            labels=[
                "operation",
                "expected behavior",
                "state invariant",
                "precondition",
                "postcondition",
                "resource bound",
                "error behavior",
            ],
            wait_for_capacity=False,
            max_oom_retries=0,
        )
        return [
            {
                **asdict(proposal),
                "model": model,
                "entities": [
                    {"text": entity["text"], "label": entity["label"], "score": entity["score"]}
                    for entity in result["entities"][:12]
                ],
            }
            for proposal, result in zip(proposals, extracted, strict=True)
        ]
