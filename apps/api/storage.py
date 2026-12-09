from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi import HTTPException


class Store:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS records (
                  kind TEXT, id TEXT, owner TEXT, body TEXT, created REAL,
                  PRIMARY KEY(kind,id)
                );
                CREATE INDEX IF NOT EXISTS owner_records ON records(owner,kind,created);
                CREATE TABLE IF NOT EXISTS events (
                  seq INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT, body TEXT
                );
                CREATE INDEX IF NOT EXISTS job_events ON events(job,seq);
            """)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.root / "workspace.sqlite3", timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def put(self, kind: str, owner: str, item: dict[str, Any]) -> None:
        with self.connection() as db:
            db.execute(
                """INSERT INTO records VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body WHERE owner=excluded.owner""",
                (kind, item["id"], owner, json.dumps(item), time.time()),
            )

    def get(self, kind: str, owner: str, key: str) -> dict[str, Any]:
        with self.connection() as db:
            row = db.execute(
                "SELECT body FROM records WHERE kind=? AND owner=? AND id=?", (kind, owner, key)
            ).fetchone()
        if row is None:
            raise HTTPException(404, "Record not found")
        return dict(json.loads(row[0]))

    def recent(
        self, kind: str, owner: str, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self.connection() as db:
            return [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT body FROM records WHERE kind=? AND owner=? ORDER BY created DESC LIMIT ? OFFSET ?",
                    (kind, owner, limit, offset),
                )
            ]

    def delete(self, kind: str, owner: str, key: str) -> None:
        with self.connection() as db:
            db.execute("DELETE FROM records WHERE kind=? AND owner=? AND id=?", (kind, owner, key))

    def event(self, job: str, stage: str, result: dict[str, Any]) -> None:
        with self.connection() as db:
            db.execute(
                "INSERT INTO events(job,body) VALUES (?,?)",
                (
                    job,
                    json.dumps(
                        {
                            "job": job,
                            "stage": stage,
                            "timestamp": time.time(),
                            "result": result,
                        }
                    ),
                ),
            )

    def events(self, job: str, after: int) -> list[dict[str, Any]]:
        with self.connection() as db:
            return [
                {"id": seq, **json.loads(body)}
                for seq, body in db.execute(
                    "SELECT seq,body FROM events WHERE job=? AND seq>? ORDER BY seq LIMIT 100",
                    (job, after),
                )
            ]
