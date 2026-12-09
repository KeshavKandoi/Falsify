from pathlib import Path

import pytest

from scripts import local_web


def test_local_configuration_does_not_execute_dotenv(tmp_path, monkeypatch):
    monkeypatch.setattr(local_web, "ROOT", tmp_path)
    for key in (
        "API_PORT",
        "WEB_PORT",
        "FALSIFY_API_URL",
        "FALSIFY_WEB_ORIGIN",
        "FALSIFY_WEB_DATA",
    ):
        monkeypatch.delenv(key, raising=False)
    (tmp_path / ".env").write_text(
        "API_PORT=8100\nWEB_PORT=3100\nFALSIFY_WEB_DATA='local data'\nOTHER='$(touch marker)'\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("WEB_PORT", "3200")
    env, api, web = local_web.configuration(offline=True, docker=True)
    assert (api, web) == (8100, 3200)
    assert env["FALSIFY_WEB_ORIGIN"] == "http://localhost:3200"
    assert env["FALSIFY_WEB_INFERENCE"] == "0"
    assert env["FALSIFY_WEB_FIXTURES"] == "1"
    assert Path(env["FALSIFY_WEB_DATA"]).is_dir()
    assert env["OTHER"] == "$(touch marker)"
    assert not (tmp_path / "marker").exists()


def test_local_configuration_rejects_invalid_port(tmp_path, monkeypatch):
    monkeypatch.setattr(local_web, "ROOT", tmp_path)
    monkeypatch.setenv("WEB_PORT", "70000")
    with pytest.raises(ValueError, match="WEB_PORT"):
        local_web.configuration(offline=False, docker=False)
