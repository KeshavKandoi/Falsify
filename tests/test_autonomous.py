import ast

from falsify import audit
from falsify.audit import Config, replay, run
from falsify.contracts import compile_contract
from falsify.execution import FIXTURES
from falsify.inference import lexical_candidates
from falsify.model import paths_for
from falsify.repository import discover, index, ingest
from falsify.search import schedule
from falsify.store import load


def test_sequence_shrinks_repeated_operation_and_replays(tmp_path):
    root = FIXTURES / "suite" / "development" / "payment_capture"
    record = run(root, tmp_path, Config(trusted_local=True))
    row = next(row for row in record["requirements"] if row["status"] == "CONFIRMED_VIOLATION")
    case = load(tmp_path, row["case"])
    assert case["inputs"]["steps"] == [{"event": "capture"}, {"event": "capture"}]
    assert replay(case, True) == [1, 2]
    generated = ast.parse(case["regression"])
    assert any(isinstance(node, ast.For) for node in ast.walk(generated))


def test_exception_contract_proves_valid_raise_and_detects_missing_raise(tmp_path):
    root = FIXTURES / "suite" / "heldout" / "invoice_guard"
    record = run(root, tmp_path, Config(trusted_local=True))
    results = {row["target"]: row["status"] for row in record["requirements"]}
    assert results == {
        "invoice_guard.process_a": "CONFIRMED_VIOLATION",
        "invoice_guard.process_b": "VERIFIED_WITHIN_MODEL",
    }
    case = load(tmp_path, next(row["case"] for row in record["requirements"] if "case" in row))
    assert "except ValueError" in case["regression"]
    assert replay(case, True) is True


def test_ranking_changes_selected_targets_under_budget(tmp_path, monkeypatch):
    async def rank(query, candidates, symbols, timeout, **options):
        return ["wallet.withdraw_correct", "wallet.withdraw"], []

    monkeypatch.setattr(audit, "semantic_rank", rank)
    record = run(
        FIXTURES / "wallet",
        tmp_path,
        Config(offline=False, trusted_local=True, max_targets=1, investigation="semantic"),
    )
    by_target = {row["target"]: row["status"] for row in record["requirements"]}
    assert by_target["wallet.withdraw_correct"] == "VERIFIED_WITHIN_MODEL"
    assert by_target["wallet.withdraw"] == "INCONCLUSIVE"


def test_dependency_search_reaches_two_hops(tmp_path):
    (tmp_path / "chain.py").write_text(
        "def launch():\n    return mid()\ndef mid():\n    return finish()\n"
        "def finish():\n    return 1\ndef elsewhere():\n    return 2\n"
    )
    symbols, graph = index(ingest(tmp_path))
    ranking = lexical_candidates("launch", "chain.launch", symbols, graph)
    assert ranking.index("chain.finish") < ranking.index("chain.elsewhere")


def test_scheduler_can_change_preference_based_on_feedback():
    sources = ingest(FIXTURES / "wallet")
    symbols, _ = index(sources)
    _, line, text = discover(sources)[0]
    contract = compile_contract(text, line)
    paths = paths_for(symbols["wallet.withdraw"], contract, 8)
    assert schedule("adaptive", contract, paths, None)[0] == "symbolic"
    assert schedule("adaptive", contract, paths, None, {"symbolic": -3, "boundary": 2})[0] == (
        "boundary"
    )
    assert schedule("fixed", contract, paths, None, {"symbolic": -3})[0] == "symbolic"


def test_generated_sequence_regression_fails_at_assertion(tmp_path):
    import os
    import subprocess
    import sys

    root = FIXTURES / "suite" / "development" / "payment_capture"
    report = run(root, tmp_path, Config(trusted_local=True))
    case_id = next(row["case"] for row in report["requirements"] if "case" in row)
    regression = tmp_path / "cases" / case_id / "test_regression.py"
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(regression)],
        env={**os.environ, "PYTHONPATH": str(root)},
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 1
    assert "AssertionError" in completed.stdout


def test_exploration_uses_prior_run_and_visits_the_deferred_wallet(tmp_path):
    root = FIXTURES / "wallet"
    config = Config(trusted_local=True, max_targets=1)
    first = run(root, tmp_path, config)
    second = run(root, tmp_path, config)
    assert first["investigation"][0]["target"] != second["investigation"][0]["target"]
    assert second["investigation"][0]["selection"] == "exploration"
    assert any(
        row["status"] == "CONFIRMED_VIOLATION"
        for row in first["requirements"] + second["requirements"]
    )


def test_adaptive_recovers_from_a_path_count_limit(tmp_path):
    root = FIXTURES / "suite" / "development" / "order_workflow"
    report = run(root, tmp_path, Config(max_paths=2, trusted_local=True))
    assert any(item.get("recovery") for item in report["requirements"])
    assert any(item["status"] == "CONFIRMED_VIOLATION" for item in report["requirements"])
