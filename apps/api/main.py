import ast
import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from falsify.audit import manifest, replay
from falsify.capabilities import docker_status, ollama_status, sie_status
from falsify.contracts import compile_contract
from falsify.inference import (
    OLLAMA_MODEL,
    PROVIDER_ERRORS,
    lexical_candidates,
    propose_contracts,
)
from falsify.repository import discover, index, ingest
from falsify.store import digest, load

from .jobs import TERMINAL, Jobs
from .repositories import FIXTURE_ROOTS, NAMES, ROOT, discover_prose, download
from .storage import Store

DOCS = ROOT / "docs" / "demo"


class Capabilities(BaseModel):
    mode: str
    recorded: bool
    fixture_execution: bool
    public_repository_indexing: bool
    public_repository_execution: bool
    authentication: str
    max_jobs: int


class RepositoryView(BaseModel):
    id: str
    name: str
    fixture: str | None
    commit: str | None
    revision: str
    files: int


class JobView(BaseModel):
    id: str
    repository: str
    task: Literal["audit", "mutation"]
    mode: Literal["deterministic", "live"]
    state: Literal["QUEUED", "RUNNING", "CANCELLING", "COMPLETED", "FAILED", "CANCELLED"]
    created: float
    contract_ids: list[str]
    finished: float | None = None
    error: str | None = None


class RepositoryInput(BaseModel):
    fixture: str | None = Field(default=None, max_length=40)
    url: str | None = Field(default=None, max_length=250)
    revision: str = Field(default="HEAD", max_length=100)


class ContractInput(BaseModel):
    repository: str = Field(max_length=32)
    source: str = Field(min_length=1, max_length=8192)
    requirement: str | None = Field(default=None, max_length=80)


class ProposalInput(BaseModel):
    repository: str = Field(max_length=32)
    target: str = Field(max_length=200)
    requirement: str = Field(max_length=80)


class AuditInput(BaseModel):
    repository: str = Field(max_length=32)
    contracts: list[str] = Field(min_length=1, max_length=16)
    mode: Literal["deterministic", "live"] = "deterministic"


def read_json(path: Path) -> dict[str, Any]:
    return dict(json.loads(path.read_text(encoding="utf-8")))


def create_app(data: Path | None = None, execution: bool | None = None) -> FastAPI:
    mode = os.getenv("FALSIFY_WEB_MODE", "local")
    local = mode == "local"
    enabled = local and (
        execution if execution is not None else os.getenv("FALSIFY_WEB_FIXTURES", "0") == "1"
    )
    inference_enabled = local and os.getenv("FALSIFY_WEB_INFERENCE", "1") == "1"
    store = Store(data or Path(os.getenv("FALSIFY_WEB_DATA", ".falsify/web")))
    jobs = Jobs(store, enabled)
    app = FastAPI(title="Falsify Workspace", version="0.1.0")

    def mutation_request(request: Request) -> None:
        allowed = os.getenv("FALSIFY_WEB_ORIGIN", "http://localhost:3000").rstrip("/")
        origin = request.headers.get("origin")
        if request.headers.get("x-falsify-workspace") != "1" or (origin and origin != allowed):
            raise HTTPException(403, "Workspace request origin rejected")

    def identity(request: Request) -> str:
        if request.method not in {"GET", "HEAD"}:
            mutation_request(request)
        token = request.cookies.get("falsify-session", "")
        if not re.fullmatch(r"[a-f0-9]{64}", token):
            raise HTTPException(401, "Open a workspace session")
        owner = hashlib.sha256(token.encode()).hexdigest()
        session = store.get("session", owner, owner)
        if session["expires"] <= time.time():
            raise HTTPException(401, "Workspace session expired")
        return owner

    Owner = Annotated[str, Depends(identity)]

    def source_root(repository: dict[str, Any]) -> Path:
        return (
            FIXTURE_ROOTS[repository["fixture"]]
            if repository.get("fixture")
            else store.root / "imports" / repository["id"]
        )

    def inventory(repository: dict[str, Any]) -> tuple[Any, Any, Any]:
        source = ingest(source_root(repository))
        symbols, graph = index(source)
        return source, symbols, graph

    def case_for(owner: str, job: str, case: str) -> dict[str, Any]:
        record = store.get("job", owner, job)
        if record["state"] != "COMPLETED" or record["task"] != "audit":
            raise HTTPException(404, "Evidence not available")
        try:
            return load(store.root / "jobs" / job / "engine", case)
        except ValueError as exc:
            raise HTTPException(404, "Evidence not found") from exc

    @app.get("/health")
    @app.get("/ready")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/capabilities", response_model=Capabilities)
    def capabilities() -> dict[str, Any]:
        return {
            "mode": mode,
            "recorded": True,
            "fixture_execution": enabled,
            "public_repository_indexing": local,
            "public_repository_execution": False,
            "authentication": "local session" if local else "disabled",
            "max_jobs": 2,
        }

    @app.post("/api/v1/session")
    def session(request: Request, response: Response) -> dict[str, bool]:
        mutation_request(request)
        if not local:
            raise HTTPException(403, "Personal workspaces are disabled in recorded mode")
        try:
            identity(request)
        except HTTPException:
            token = secrets.token_hex(32)
            owner = hashlib.sha256(token.encode()).hexdigest()
            store.put("session", owner, {"id": owner, "expires": time.time() + 8 * 3600})
            response.set_cookie(
                "falsify-session",
                token,
                httponly=True,
                samesite="strict",
                max_age=8 * 3600,
                secure=os.getenv("FALSIFY_SECURE_COOKIES") == "1",
            )
        return {"active": True}

    @app.delete("/api/v1/session", status_code=204)
    def delete_session(response: Response, owner: Owner) -> Response:
        with jobs.lock:
            if any(item[0] == owner for item in jobs.active.values()):
                raise HTTPException(
                    409, "Cancel or finish active jobs before deleting the workspace"
                )
            with store.connection() as db:
                for (key,) in db.execute(
                    "SELECT id FROM records WHERE owner=? AND kind='job'", (owner,)
                ):
                    shutil.rmtree(store.root / "jobs" / key, ignore_errors=True)
                    db.execute("DELETE FROM events WHERE job=?", (key,))
                for (key,) in db.execute(
                    "SELECT id FROM records WHERE owner=? AND kind='repository'", (owner,)
                ):
                    shutil.rmtree(store.root / "imports" / key, ignore_errors=True)
                db.execute("DELETE FROM records WHERE owner=?", (owner,))
        response.delete_cookie("falsify-session")
        response.status_code = 204
        return response

    @app.get("/api/v1/providers")
    async def providers() -> dict[str, Any]:
        if not local:
            return {"sie": False, "ollama": False, "docker": "disabled", "fixture_execution": False}
        if inference_enabled:
            sie, ollama, docker = await asyncio.gather(
                sie_status(),
                asyncio.to_thread(ollama_status),
                asyncio.to_thread(docker_status),
            )
        else:
            sie, ollama = {"available": False}, {"available": False}
            docker = await asyncio.to_thread(docker_status)
        return {
            "sie": sie["available"],
            "ollama": ollama["available"],
            "docker": docker,
            "fixture_execution": enabled and docker == "ready",
            "inference_enabled": inference_enabled,
        }

    @app.get("/api/v1/demo/scenarios")
    def scenarios() -> list[dict[str, str]]:
        return [{"id": key, "name": value} for key, value in NAMES.items()]

    @app.get("/api/v1/demo/recorded")
    def recorded() -> dict[str, Any]:
        return {
            "counterexample": read_json(DOCS / "counterexample.json"),
            "proposal": read_json(DOCS / "contract-proposal.json"),
            "inference": read_json(DOCS / "live-inference.json"),
            "contract": (DOCS / "wallet.contract").read_text(),
            "source": (FIXTURE_ROOTS["wallet"] / "wallet.py").read_text(),
            "regression": (DOCS / "test_regression.py").read_text(),
        }

    @app.get("/api/v1/benchmarks")
    def benchmarks() -> dict[str, Any]:
        return read_json(ROOT / "benchmarks" / "live-results.json")

    @app.get("/api/v1/mutation-baseline")
    def mutation_baseline() -> dict[str, Any]:
        return read_json(ROOT / "benchmarks" / "mutation-readiness.json")

    @app.post("/api/v1/repositories", status_code=201, response_model=RepositoryView)
    def create_repository(payload: RepositoryInput, owner: Owner) -> dict[str, Any]:
        if bool(payload.fixture) == bool(payload.url):
            raise HTTPException(422, "Choose one fixture or GitHub URL")
        if len(store.recent("repository", owner, 10)) >= 10:
            raise HTTPException(429, "Workspace repository limit reached")
        key = uuid4().hex
        if payload.fixture:
            if payload.fixture not in FIXTURE_ROOTS:
                raise HTTPException(404, "Fixture not found")
            root = FIXTURE_ROOTS[payload.fixture]
            name, commit = NAMES[payload.fixture], None
        else:
            root = store.root / "imports" / key
            try:
                name, commit = download(payload.url or "", payload.revision, root)
            except (ValueError, zipfile.BadZipFile, httpx.HTTPError, OSError) as exc:
                shutil.rmtree(root, ignore_errors=True)
                raise HTTPException(422, "Could not import this public GitHub snapshot") from exc
        files = ingest(root)
        item = {
            "id": key,
            "name": name,
            "fixture": payload.fixture,
            "commit": commit,
            "revision": digest(manifest(files)),
            "files": len(files),
        }
        store.put("repository", owner, item)
        return item

    @app.get("/api/v1/repositories", response_model=list[RepositoryView])
    def repositories(owner: Owner, offset: int = Query(0, ge=0)) -> list[dict[str, Any]]:
        return store.recent("repository", owner, offset=offset)

    @app.get("/api/v1/repositories/{key}", response_model=RepositoryView)
    def repository(key: str, owner: Owner) -> dict[str, Any]:
        return store.get("repository", owner, key)

    @app.delete("/api/v1/repositories/{key}", status_code=204)
    def delete_repository(key: str, owner: Owner) -> Response:
        item = repository(key, owner)
        if any(job["repository"] == key for job in store.recent("job", owner, 1000)):
            raise HTTPException(
                409, "Delete the workspace to remove a repository with audit history"
            )
        if not item["fixture"]:
            shutil.rmtree(source_root(item), ignore_errors=True)
        for contract in store.recent("contract", owner, 1000):
            if contract["repository"] == key:
                store.delete("contract", owner, contract["id"])
        store.delete("repository", owner, key)
        return Response(status_code=204)

    @app.get("/api/v1/repositories/{key}/files")
    def files(key: str, owner: Owner, path: str | None = None) -> Any:
        source, _, _ = inventory(repository(key, owner))
        if path is None:
            return [{"path": item.path, "digest": item.digest} for item in source]
        match = next((item for item in source if item.path == path), None)
        if match is None:
            raise HTTPException(404, "Indexed file not found")
        return {"path": match.path, "text": match.text, "digest": match.digest}

    @app.get("/api/v1/repositories/{key}/symbols")
    def symbols(key: str, owner: Owner) -> list[dict[str, Any]]:
        _, entries, _ = inventory(repository(key, owner))
        return [
            {
                "name": symbol.name,
                "path": symbol.source.path,
                "line": symbol.node.lineno,
                "body": symbol.body,
            }
            for symbol in list(entries.values())[:100]
        ]

    @app.get("/api/v1/repositories/{key}/graph")
    def graph(key: str, owner: Owner) -> dict[str, Any]:
        _, entries, edges = inventory(repository(key, owner))
        nodes = list(entries)[:50]
        return {
            "nodes": nodes,
            "edges": [
                [start, end] for start, end in edges.edges if start in nodes and end in nodes
            ],
        }

    @app.post("/api/v1/repositories/{key}/discover")
    @app.get("/api/v1/repositories/{key}/requirements")
    def requirements(key: str, owner: Owner) -> dict[str, Any]:
        from dataclasses import asdict

        source, entries, graph_data = inventory(repository(key, owner))
        drafts = [
            {"path": path, "line": line, "source": raw} for path, line, raw in discover(source)
        ]
        prose = [
            {**asdict(item), "candidates": lexical_candidates(item.text, "", entries, graph_data)}
            for item in discover_prose(source)
        ]
        return {"contracts": drafts, "prose": prose}

    def verified(payload: ContractInput, owner: str) -> tuple[dict[str, Any], str]:
        repo = repository(payload.repository, owner)
        source, entries, _ = inventory(repo)
        try:
            contract = compile_contract(payload.source)
        except (ValueError, SyntaxError) as exc:
            raise HTTPException(422, str(exc)) from exc
        target = f"{contract.module}.{contract.function}"
        if target not in entries:
            raise HTTPException(422, "Contract target is outside the indexed repository")
        if payload.requirement and payload.requirement not in {
            item.id for item in discover_prose(source)
        }:
            raise HTTPException(422, "Source requirement is outside the indexed repository")
        return repo, target

    @app.post("/api/v1/contracts/validate")
    def validate(payload: ContractInput, owner: Owner) -> dict[str, Any]:
        _, target = verified(payload, owner)
        return {"valid": True, "target": target, "hash": digest(payload.source)}

    @app.post("/api/v1/contracts/propose")
    def propose(payload: ProposalInput, owner: Owner) -> dict[str, Any]:
        repo = repository(payload.repository, owner)
        if not inference_enabled:
            raise HTTPException(403, "Web inference is disabled")
        if not repo["fixture"]:
            raise HTTPException(403, "Web inference is restricted to bundled fixtures")
        source, entries, _ = inventory(repo)
        item = next(
            (item for item in discover_prose(source) if item.id == payload.requirement), None
        )
        symbol = entries.get(payload.target)
        if item is None or symbol is None or symbol.node.returns is None:
            raise HTTPException(422, "Select a valid requirement and a typed function")
        signature = (
            f"{symbol.name}({ast.unparse(symbol.node.args)}) -> {ast.unparse(symbol.node.returns)}"
        )
        try:
            return propose_contracts(
                item.text, [signature], os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
            )
        except PROVIDER_ERRORS as exc:
            raise HTTPException(503, "Ollama did not return a valid draft") from exc

    @app.post("/api/v1/contracts", status_code=201)
    def save_contract(payload: ContractInput, owner: Owner) -> dict[str, Any]:
        repo, target = verified(payload, owner)
        contract = {
            **payload.model_dump(),
            "id": uuid4().hex,
            "target": target,
            "revision": repo["revision"],
            "hash": digest(payload.source),
            "approved": False,
        }
        store.put("contract", owner, contract)
        return contract

    @app.get("/api/v1/contracts")
    def contracts(owner: Owner) -> list[dict[str, Any]]:
        return store.recent("contract", owner)

    @app.post("/api/v1/contracts/{key}/approve")
    def approve(key: str, owner: Owner) -> dict[str, Any]:
        item = {**store.get("contract", owner, key), "approved": True}
        store.put("contract", owner, item)
        return item

    @app.patch("/api/v1/contracts/{key}")
    def revise(key: str, payload: ContractInput, owner: Owner) -> dict[str, Any]:
        previous = store.get("contract", owner, key)
        if previous["repository"] != payload.repository:
            raise HTTPException(422, "Contract revision must stay in the same repository")
        return save_contract(payload, owner)

    def launch(payload: AuditInput, owner: str, task: str) -> dict[str, Any]:
        if payload.mode == "live" and not inference_enabled:
            raise HTTPException(403, "Web inference is disabled")
        repo = repository(payload.repository, owner)
        if not repo["fixture"]:
            raise HTTPException(403, "Execution is restricted to bundled fixture repositories")
        chosen = [store.get("contract", owner, key) for key in dict.fromkeys(payload.contracts)]
        if any(
            not item["approved"]
            or item["repository"] != repo["id"]
            or item["revision"] != repo["revision"]
            for item in chosen
        ):
            raise HTTPException(409, "Each contract must be approved for this repository revision")
        return jobs.submit(owner, repo["id"], source_root(repo), chosen, payload.mode, task)

    @app.post("/api/v1/audits", status_code=202, response_model=JobView)
    @app.post("/api/v1/demo/run", status_code=202, response_model=JobView)
    def audit(payload: AuditInput, owner: Owner) -> dict[str, Any]:
        return launch(payload, owner, "audit")

    @app.post("/api/v1/mutations", status_code=202, response_model=JobView)
    def mutation(payload: AuditInput, owner: Owner) -> dict[str, Any]:
        return launch(payload, owner, "mutation")

    @app.get("/api/v1/audits", response_model=list[JobView])
    def audits(owner: Owner, offset: int = Query(0, ge=0)) -> list[dict[str, Any]]:
        return store.recent("job", owner, offset=offset)

    @app.get("/api/v1/audits/{key}", response_model=JobView)
    @app.get("/api/v1/mutations/{key}", response_model=JobView)
    def job(key: str, owner: Owner) -> dict[str, Any]:
        return store.get("job", owner, key)

    @app.post("/api/v1/audits/{key}/cancel", response_model=JobView)
    def cancel(key: str, owner: Owner) -> dict[str, Any]:
        return jobs.cancel(owner, key)

    @app.get("/api/v1/audits/{key}/results")
    def results(key: str, owner: Owner) -> dict[str, Any]:
        return store.get("result", owner, key)["report"]

    @app.get("/api/v1/audits/{key}/events")
    async def events(
        key: str,
        request: Request,
        owner: Owner,
        after: int = Query(0, ge=0),
        format: Literal["sse", "json"] = "sse",
    ) -> Any:
        job(key, owner)
        if format == "json":
            return store.events(key, after)
        cursor = request.headers.get("last-event-id", str(after))
        if not cursor.isdigit() or len(cursor) > 15:
            raise HTTPException(400, "Invalid event cursor")

        async def stream() -> Any:
            last = int(cursor)
            while not await request.is_disconnected():
                batch = store.events(key, last)
                for event in batch:
                    last = event["id"]
                    yield f"id: {last}\ndata: {json.dumps(event)}\n\n"
                if len(batch) < 100 and job(key, owner)["state"] in TERMINAL:
                    remaining = store.events(key, last)
                    if not remaining:
                        break
                    continue
                await asyncio.sleep(0.25)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/v1/audits/{key}/report")
    def report(key: str, owner: Owner, format: Literal["json", "sarif"] = "json") -> Response:
        data = results(key, owner)
        if format == "sarif":
            findings = [
                {
                    "ruleId": row["id"],
                    "message": {"text": row["requirement"]},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": row["implementation"]},
                                "region": {"startLine": row["implementation_line"]},
                            }
                        }
                    ],
                }
                for row in data.get("requirements", [])
                if row["status"] == "CONFIRMED_VIOLATION"
            ]
            data = {
                "version": "2.1.0",
                "runs": [{"tool": {"driver": {"name": "Falsify"}}, "results": findings}],
            }
        return Response(
            json.dumps(data, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="falsify.{format}"'},
        )

    @app.get("/api/v1/counterexamples/{key}/{case}")
    def evidence(key: str, case: str, owner: Owner) -> dict[str, Any]:
        return {
            name: value
            for name, value in case_for(owner, key, case).items()
            if name not in {"repository", "environment"}
        }

    @app.get("/api/v1/counterexamples/{key}/{case}/regression")
    def regression(key: str, case: str, owner: Owner) -> Response:
        return PlainTextResponse(
            case_for(owner, key, case)["regression"],
            headers={"Content-Disposition": 'attachment; filename="test_regression.py"'},
        )

    @app.post("/api/v1/counterexamples/{key}/{case}/replay")
    def reproduce(key: str, case: str, owner: Owner) -> dict[str, Any]:
        if not enabled:
            raise HTTPException(403, "Fixture replay is disabled")
        item = case_for(owner, key, case)
        try:
            actual = replay(item, False)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            raise HTTPException(503, "Docker replay could not confirm this case") from exc
        return {"status": "REPRODUCED", "actual": actual}

    return app
