import io
import os
import time
import zipfile

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from apps.api.main import create_app
from apps.api.repositories import github_coordinates, unpack_source

REQUEST = {"x-falsify-workspace": "1"}
PREFIX = "/api/v1"


def connect(client, fixture="wallet"):
    assert client.post(f"{PREFIX}/session", headers=REQUEST).status_code == 200
    return client.post(f"{PREFIX}/repositories", headers=REQUEST, json={"fixture": fixture}).json()


def approve(client, repository):
    path = f"{PREFIX}/repositories/{repository['id']}/requirements"
    source = client.get(path).json()["contracts"][0]["source"]
    payload = {"repository": repository["id"], "source": source}
    draft = client.post(f"{PREFIX}/contracts", headers=REQUEST, json=payload).json()
    response = client.post(f"{PREFIX}/contracts/{draft['id']}/approve", headers=REQUEST)
    assert response.json()["approved"]
    return draft, payload


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b",
        "https://github.com.evil.test/a/b",
        "https://127.0.0.1/a/b",
        "https://github.com/a/../b",
        "https://github.com/a/b?redirect=evil",
    ],
)
def test_github_url_allowlist(url):
    with pytest.raises(ValueError):
        github_coordinates(url, "main")


def test_archive_paths_and_size(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("r/../../escape.py", "unsafe")
        archive.writestr("r/main.py", "def main(): pass")
    unpack_source(buffer.getvalue(), tmp_path / "target")
    assert list((tmp_path / "target").iterdir()) == [tmp_path / "target/main.py"]
    assert not (tmp_path / "escape.py").exists()


def test_recorded_and_session_ownership(tmp_path):
    app = create_app(tmp_path, execution=False)
    first, second = TestClient(app), TestClient(app)
    evidence = first.get(f"{PREFIX}/demo/recorded").json()
    assert evidence["counterexample"]["actual_result"] == 1
    assert first.post(f"{PREFIX}/session").status_code == 403
    assert (
        first.post(
            f"{PREFIX}/session", headers={**REQUEST, "origin": "https://other.example"}
        ).status_code
        == 403
    )
    one = connect(first)
    prose = first.get(f"{PREFIX}/repositories/{one['id']}/requirements").json()["prose"]
    assert any("An invalid withdrawal leaves" in item["text"] for item in prose)
    connect(second)
    assert second.get(f"{PREFIX}/repositories/{one['id']}").status_code == 404
    assert (
        first.get(
            f"{PREFIX}/repositories/{one['id']}/files", params={"path": "../../etc/passwd"}
        ).status_code
        == 404
    )
    assert first.delete(f"{PREFIX}/session", headers=REQUEST).status_code == 204
    assert first.get(f"{PREFIX}/repositories").status_code == 401


def test_review_versions_and_public_execution_gate(tmp_path):
    client = TestClient(create_app(tmp_path, execution=False))
    repo = connect(client)
    draft, payload = approve(client, repo)
    assert (
        client.post(
            f"{PREFIX}/contracts/validate",
            headers=REQUEST,
            json={**payload, "source": "not a contract"},
        ).status_code
        == 422
    )
    new = client.patch(f"{PREFIX}/contracts/{draft['id']}", headers=REQUEST, json=payload).json()
    assert new["id"] != draft["id"] and not new["approved"]
    request = {"repository": repo["id"], "contracts": [new["id"]]}
    assert client.post(f"{PREFIX}/audits", headers=REQUEST, json=request).status_code == 409
    assert (
        client.post(
            f"{PREFIX}/audits", headers=REQUEST, json={**request, "contracts": [draft["id"]]}
        ).status_code
        == 403
    )


@pytest.mark.skipif(os.getenv("FALSIFY_LIVE_DOCKER") != "1", reason="Requires local Docker")
def test_fixture_events_replay_and_exports(tmp_path):
    client = TestClient(create_app(tmp_path, execution=True))
    repo = connect(client)
    draft, _ = approve(client, repo)
    response = client.post(
        f"{PREFIX}/audits",
        headers=REQUEST,
        json={"repository": repo["id"], "contracts": [draft["id"]]},
    )
    assert response.status_code == 202
    key = response.json()["id"]
    for _ in range(350):
        state = client.get(f"{PREFIX}/audits/{key}").json()["state"]
        if state in {"COMPLETED", "FAILED", "CANCELLED"}:
            break
        time.sleep(0.1)
    assert state == "COMPLETED"
    text = client.get(f"{PREFIX}/audits/{key}/events").text
    rows = client.get(f"{PREFIX}/audits/{key}/results").json()["requirements"]
    assert "contract.compiled" in text and "replay.completed" in text, rows
    last = [line[4:] for line in text.splitlines() if line.startswith("id: ")][-1]
    assert client.get(f"{PREFIX}/audits/{key}/events", headers={"last-event-id": last}).text == ""
    row = next(row for row in rows if "case" in row)
    assert row["expected_result"] == 0 and row["actual"] == 1
    path = f"{PREFIX}/counterexamples/{key}/{row['case']}"
    assert "assert" in client.get(f"{path}/regression").text
    assert client.post(f"{path}/replay", headers=REQUEST).json()["actual"] == 1
    assert client.get(f"{PREFIX}/audits/{key}/report?format=sarif").json()["runs"][0]["results"]


def test_recovery_and_recorded_only_capabilities(tmp_path, monkeypatch):
    from apps.api.jobs import Jobs
    from apps.api.storage import Store

    store = Store(tmp_path / "recovery")
    store.put("job", "owner", {"id": "interrupted", "state": "RUNNING"})
    Jobs(store, False)
    assert store.get("job", "owner", "interrupted")["state"] == "FAILED"
    assert store.events("interrupted", 0)[0]["stage"] == "job.failed"
    monkeypatch.setenv("FALSIFY_WEB_MODE", "recorded")
    client = TestClient(create_app(tmp_path / "recorded", execution=True))
    assert client.post(f"{PREFIX}/session", headers=REQUEST).status_code == 403
    assert client.get(f"{PREFIX}/providers").json()["fixture_execution"] is False
    assert client.get(f"{PREFIX}/demo/recorded").status_code == 200


def test_cancel_job_preserves_terminal_state(tmp_path, monkeypatch):
    import threading

    from apps.api import jobs

    started, continue_job = threading.Event(), threading.Event()

    def paused(*args, **kwargs):
        started.set()
        assert continue_job.wait(3)
        kwargs["event_handler"]("verification.result", {"status": "INCONCLUSIVE"})

    monkeypatch.setattr(jobs, "run", paused)
    client = TestClient(create_app(tmp_path, execution=True))
    repo = connect(client)
    draft, _ = approve(client, repo)
    key = client.post(
        f"{PREFIX}/audits",
        headers=REQUEST,
        json={
            "repository": repo["id"],
            "contracts": [draft["id"]],
        },
    ).json()["id"]
    assert started.wait(3)
    assert (
        client.post(f"{PREFIX}/audits/{key}/cancel", headers=REQUEST).json()["state"]
        == "CANCELLING"
    )
    continue_job.set()
    for _ in range(30):
        state = client.get(f"{PREFIX}/audits/{key}").json()["state"]
        if state == "CANCELLED":
            break
        time.sleep(0.03)
    assert state == "CANCELLED"
    assert client.get(f"{PREFIX}/audits/{key}/results").status_code == 404


def test_offline_workspace_disables_inference_requests(tmp_path, monkeypatch):
    from apps.api import main

    def unavailable():
        pytest.fail("Offline workspace attempted inference")

    monkeypatch.setenv("FALSIFY_WEB_INFERENCE", "0")
    monkeypatch.setattr(main, "sie_status", unavailable)
    monkeypatch.setattr(main, "ollama_status", unavailable)
    client = TestClient(create_app(tmp_path, execution=False))
    status = client.get(f"{PREFIX}/providers").json()
    assert not status["sie"] and not status["ollama"] and not status["inference_enabled"]
    repo = connect(client)
    draft, _ = approve(client, repo)
    job = {"repository": repo["id"], "contracts": [draft["id"]], "mode": "live"}
    response = client.post(f"{PREFIX}/audits", headers=REQUEST, json=job)
    assert response.status_code == 403
    assert response.json()["detail"] == "Web inference is disabled"
