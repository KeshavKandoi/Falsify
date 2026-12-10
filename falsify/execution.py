"""Independent execution of a previously validated standalone function."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from .repository import Symbol

IMAGE = "python:3.12-slim"
SCALAR_RUNTIME_SECONDS = 5
SEQUENCE_RUNTIME_SECONDS = 10
DOCKER_STARTUP_SECONDS = 10
FIXTURES = Path(__file__).resolve().parent / "fixtures"
WORKER = """
import json
import signal
import sys

def runtime_exceeded(_signal, _frame):
    raise SystemExit("Verification worker exceeded its runtime limit")

payload = json.load(sys.stdin)
if payload["runtime_limit"] is not None:
    signal.signal(signal.SIGALRM, runtime_exceeded)
    signal.alarm(payload["runtime_limit"])
namespace = {"__builtins__": {"ValueError": ValueError}}
exec(compile(payload["definition"], "<validated-function>", "exec"), namespace)
function = namespace[payload["name"]]
if payload["sequence"] is None:
    try:
        value = function(**payload["inputs"])
    except ValueError:
        value = {"exception": "ValueError"}
else:
    sequence = payload["sequence"]
    state = sequence["initial"]
    value = []
    for action in sequence["steps"]:
        state = function(**{**action, sequence["state"]: state})
        value.append(state)
print(json.dumps(value))
"""


def execute(
    symbol: Symbol,
    values: dict[str, Any],
    timeout: float,
    trusted_local: bool,
    *,
    sequence: dict[str, Any] | None = None,
) -> Any:
    args = ["/usr/local/bin/python", "-I", "-S", "-B", "-c", WORKER]
    container = f"falsify-{uuid.uuid4().hex}"
    if trusted_local:
        origin = (FIXTURES / symbol.source.path).resolve()
        if not origin.is_relative_to(FIXTURES.resolve()):
            raise ValueError("Invalid fixture source path")
        args[0] = sys.executable
    else:
        args = [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "-i",
            "--name",
            container,
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--user=65534:65534",
            "--memory=256m",
            "--cpus=1",
            "--pids-limit=32",
            IMAGE,
            *args,
        ]
    # Annotations were validated but cannot resolve against the empty builtins map.
    definition = ast.parse(symbol.body).body[0]
    assert isinstance(definition, ast.FunctionDef)
    definition.returns = None
    for arg in definition.args.args:
        arg.annotation = None
    payload = json.dumps(
        {
            "definition": ast.unparse(definition),
            "name": symbol.node.name,
            "inputs": values,
            "sequence": sequence,
            "runtime_limit": None
            if trusted_local
            else (SEQUENCE_RUNTIME_SECONDS if sequence is not None else SCALAR_RUNTIME_SECONDS),
        }
    )
    try:
        result = subprocess.run(
            args,
            input=payload,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env={"PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"},
        )
    except subprocess.TimeoutExpired:
        if not trusted_local:
            subprocess.run(
                ["docker", "rm", "-f", container], capture_output=True, check=False, timeout=3
            )
        raise
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:500] or "Interpreter failed")
    return json.loads(result.stdout)


def bundled_fixture(root: Path) -> bool:
    resolved = root.resolve()
    return resolved in {(FIXTURES / "wallet").resolve(), (FIXTURES / "heldout").resolve()} or (
        resolved.parent.parent == (FIXTURES / "suite").resolve()
        and resolved.parent.name in {"development", "heldout"}
        and (resolved / "README.md").is_file()
    )
