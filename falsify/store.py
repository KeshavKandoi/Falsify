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
