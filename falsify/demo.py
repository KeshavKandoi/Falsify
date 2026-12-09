"""Live demonstration with separate model proposals and reviewed evidence."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .audit import Config, replay, run
from .execution import FIXTURES
from .inference import OLLAMA_MODEL, PROVIDER_ERRORS, propose_contracts
from .store import load


def live_demo(output: Path) -> dict[str, Any]:
    root = FIXTURES / "wallet"
    text = (
        "An invalid withdrawal leaves the wallet balance unchanged. "
        "A withdrawal is invalid when its amount is zero, negative, or greater than the balance."
    )
    model = os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
    output.mkdir(parents=True, exist_ok=True)
    try:
        draft = propose_contracts(
            text, ["wallet.withdraw(balance: int, amount: int) -> int"], model
        )
    except PROVIDER_ERRORS as exc:
        raise ValueError(f"Live Ollama contract generation failed for {model}: {exc}") from exc
    (output / "unreviewed-proposal.json").write_text(json.dumps(draft, indent=2), encoding="utf-8")
    evidence = run(root, output, Config(offline=False, timeout=180))
    evidence["contract_proposal"] = draft
    evidence["replayed_cases"] = [
        {"case": row["case"], "actual": replay(load(output, row["case"]), False)}
        for row in evidence["requirements"]
        if row["status"] == "CONFIRMED_VIOLATION"
    ]
    (output / "live-demo.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    capabilities = {event.get("capability") for event in evidence["inference"]}
    if not {"encode", "score"} <= capabilities or not evidence["replayed_cases"]:
        raise ValueError(f"Live workflow did not complete. See {output / 'live-demo.json'}")
    if any(row["status"] == "EXECUTION_ERROR" for row in evidence["requirements"]):
        raise ValueError(f"Live workflow has execution errors. See {output / 'live-demo.json'}")
    return evidence
