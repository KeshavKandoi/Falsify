from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from falsify.audit import Config, run
from falsify.contracts import Expr, compile_contract
from falsify.mutation import check_mutants
from falsify.repository import ingest

from .storage import Store

TERMINAL = {"COMPLETED", "FAILED", "CANCELLED"}


def expected_scalar(source: str, requirement: str, values: dict[str, Any]) -> Any:
    def references_result(expression: Expr) -> bool:
        return (expression.op == "name" and expression.value == "result") or any(
            references_result(child) for child in expression.children
        )

    contract = compile_contract(source)
    if contract.sequence:
        return None
    clause = next((item for item in contract.ensures if item.id == requirement), None)
    if not clause or clause.exception:
        return None
    expression = clause.expression
    if expression.op == "implies":
        antecedent, expression = expression.children
        if references_result(antecedent) or not antecedent.evaluate(values):
            return None
    if expression.op != "Eq":
        return None
    left, right = expression.children
    if right.op == "name" and right.value == "result":
        left, right = right, left
    if left.op == "name" and left.value == "result" and not references_result(right):
        return right.evaluate(values)
    return None


class Cancelled(Exception):
    pass


class Jobs:
    def __init__(self, store: Store, enabled: bool):
        self.store = store
        self.enabled = enabled
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="fixture")
        self.active: dict[str, tuple[str, threading.Event]] = {}
        self.lock = threading.Lock()
        with store.connection() as db:
            rows = db.execute("""SELECT id, owner FROM records WHERE kind='job'
                AND json_extract(body,'$.state') IN ('QUEUED','RUNNING','CANCELLING')""").fetchall()
        for key, owner in rows:
            job = store.get("job", owner, key)
            store.put(
                "job",
                owner,
                {**job, "state": "FAILED", "error": "Service restarted during execution"},
            )
            store.event(key, "job.failed", {"reason": "Service restarted during execution"})

    def submit(
        self,
        owner: str,
        repository_id: str,
        fixture: Path,
        contracts: list[dict[str, Any]],
        mode: str,
        task: str = "audit",
    ) -> dict[str, Any]:
        if not self.enabled:
            raise HTTPException(403, "Fixture execution is disabled")
        with self.lock:
            if len(self.active) >= 2 or any(entry[0] == owner for entry in self.active.values()):
                raise HTTPException(429, "Fixture worker is at capacity")
            key = uuid4().hex
            cancel = threading.Event()
            job = {
                "id": key,
                "repository": repository_id,
                "state": "QUEUED",
                "task": task,
                "mode": mode,
                "created": time.time(),
                "contract_ids": [item["id"] for item in contracts],
            }
            self.store.put("job", owner, job)
            self.store.event(key, "job.queued", {"task": task})
            self.active[key] = (owner, cancel)
            self.executor.submit(self.execute, owner, job, fixture, contracts, cancel)
            return job

    def cancel(self, owner: str, key: str) -> dict[str, Any]:
        with self.lock:
            job = self.store.get("job", owner, key)
            if key in self.active and job["state"] not in TERMINAL:
                self.active[key][1].set()
                job["state"] = "CANCELLING"
                self.store.put("job", owner, job)
                self.store.event(key, "job.cancelling", {})
            return job

    def execute(
        self,
        owner: str,
        job: dict[str, Any],
        fixture: Path,
        contracts: list[dict[str, Any]],
        cancel: threading.Event,
    ) -> None:
        key = job["id"]
        workspace = self.store.root / "jobs" / key
        target = workspace / "snapshot"

        def publish(stage: str, result: dict[str, Any]) -> None:
            if cancel.is_set():
                raise Cancelled
            self.store.event(key, stage, result)

        state = "FAILED"
        error: str | None = "Fixture job was interrupted"
        try:
            publish("job.started", {"mode": job["mode"]})
            with self.lock:
                if cancel.is_set():
                    raise Cancelled
                self.store.put("job", owner, {**job, "state": "RUNNING"})
            target.mkdir(parents=True)
            for file in ingest(fixture):
                if file.path.endswith(".py"):
                    destination = target / file.path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_text(file.text, encoding="utf-8")
            for number, contract in enumerate(contracts):
                (target / f"approved_{number}.contract").write_text(
                    contract["source"], encoding="utf-8"
                )
            if job["task"] == "mutation":
                report = check_mutants(target, workspace / "engine", 5, 55)
                publish(
                    "mutation.completed",
                    {"killed": report["killed"], "eligible": report["denominator"]},
                )
            else:
                report = run(
                    target,
                    workspace / "engine",
                    Config(offline=job["mode"] != "live", timeout=100, use_history=False),
                    event_handler=publish,
                )
                for field in ("repository", "output", "manifest"):
                    report.pop(field, None)
                for row in report["requirements"]:
                    if row["status"] == "EXECUTION_ERROR":
                        row["reason"] = (
                            "Fixture execution or inference was unavailable. Check the local services."
                        )
                provenance = {
                    clause.id: item["source"]
                    for item in contracts
                    for clause in compile_contract(item["source"]).ensures
                }
                for row in report["requirements"]:
                    if "case" in row:
                        row["expected_result"] = expected_scalar(
                            provenance[row["id"]], row["id"], row["inputs"]
                        )
                report["approved_contracts"] = [
                    {key: item[key] for key in ("id", "revision", "hash", "target")}
                    for item in contracts
                ]
            self.store.put("result", owner, {"id": key, "report": report})
            state, error = "COMPLETED", None
        except Cancelled:
            state, error = "CANCELLED", None
        except (OSError, ValueError, RuntimeError, KeyError):
            state, error = (
                "FAILED",
                "Fixture verification failed. Check the local worker and services.",
            )
        finally:
            with self.lock:
                if cancel.is_set():
                    state, error = "CANCELLED", None
                self.store.put(
                    "job", owner, {**job, "state": state, "error": error, "finished": time.time()}
                )
                self.store.event(key, f"job.{state.lower()}", {})
                self.active.pop(key, None)
