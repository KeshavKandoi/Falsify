"""Transactional local history and content-addressed case records."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


def canonical(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(data: Any) -> str:
    return hashlib.sha256(canonical(data).encode()).hexdigest()


def output_root() -> Path:
    return Path(os.getenv("FALSIFY_OUTPUT", ".falsify")).resolve()


def connect(output: Path) -> sqlite3.Connection:
    output.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(output / "history.sqlite3")
    with db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            db.close()
            raise ValueError(f"Unsupported history schema version {version}")
        db.execute("CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, record TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, record TEXT NOT NULL)")
        db.execute("PRAGMA user_version = 1")
    return db


def save(output: Path, report: dict[str, Any], cases: list[tuple[str, dict[str, Any]]]) -> None:
    with closing(connect(output)) as db, db:
        db.executemany(
            "INSERT OR IGNORE INTO cases VALUES (?, ?)",
            [(case_id, canonical(case)) for case_id, case in cases],
        )
        db.execute("INSERT INTO runs(record) VALUES (?)", (canonical(report),))


def load(output: Path, case_id: str | None = None) -> dict[str, Any]:
    with closing(connect(output)) as db:
        if case_id is None:
            found = db.execute("SELECT record FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        else:
            if not re.fullmatch(r"CASE-[0-9a-f]{64}", case_id):
                raise ValueError("Invalid case ID")
            found = db.execute("SELECT record FROM cases WHERE id = ?", (case_id,)).fetchone()
    if found is None:
        raise ValueError("No matching record")
    record = json.loads(found[0])
    if case_id is not None and f"CASE-{digest(record)}" != case_id:
        raise ValueError("Evidence hash mismatch")
    return dict(record)


def investigation_history(output: Path, repository: str, revision: str) -> dict[str, Any]:
    """Summarize comparable prior audits of the same source snapshot."""
    from .investigation import History

    if not (output / "history.sqlite3").is_file():
        return {}
    totals: dict[str, list[Any]] = {}
    with closing(connect(output)) as db:
        records = db.execute(
            "SELECT record FROM runs WHERE json_extract(record, '$.revision') = ? "
            "AND json_extract(record, '$.repository') = ?",
            (revision, repository),
        )
        for (raw,) in records:
            seen: set[str] = set()
            for row in json.loads(raw)["requirements"]:
                if "investigation_order" not in row:
                    continue
                target = row["target"]
                item = totals.setdefault(target, [0, 0, 0, set()])
                if target not in seen:
                    item[0] += 1
                    seen.add(target)
                status = row["status"]
                item[1] += status == "CONFIRMED_VIOLATION"
                item[2] += status in {"INCONCLUSIVE", "UNSUPPORTED"}
                if status in {
                    "CONFIRMED_VIOLATION",
                    "VERIFIED_WITHIN_MODEL",
                    "NO_COUNTEREXAMPLE_FOUND",
                }:
                    item[3].add(row["id"])
    return {
        key: History(value[0], value[1], value[2], frozenset(value[3]))
        for key, value in totals.items()
    }
