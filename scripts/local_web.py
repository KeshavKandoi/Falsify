from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "apps" / "web"


def configuration(offline: bool, docker: bool) -> tuple[dict[str, str], int, int]:
    env = os.environ.copy()
    dotenv = ROOT / ".env"
    if dotenv.is_file():
        for number, line in enumerate(dotenv.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, separator, value = line.partition("=")
            if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
                raise ValueError(f"Invalid .env assignment on line {number}")
            entries = shlex.split(value, comments=True)
            if len(entries) > 1:
                raise ValueError(f"Quote values containing spaces in .env on line {number}")
            env.setdefault(key, entries[0] if entries else "")
    ports = []
    for key, default in (("API_PORT", "8000"), ("WEB_PORT", "3000")):
        raw = env.get(key, default)
        if not raw.isascii() or not raw.isdigit() or not 1 <= int(raw) <= 65535:
            raise ValueError(f"{key} must be a port from 1 to 65535")
        ports.append(int(raw))
    if ports[0] == ports[1]:
        raise ValueError("API_PORT and WEB_PORT must be different")
    if offline:
        env["FALSIFY_WEB_INFERENCE"] = "0"
    if docker:
        env["FALSIFY_WEB_FIXTURES"] = "1"
    for key in ("FALSIFY_WEB_INFERENCE", "FALSIFY_WEB_FIXTURES"):
        if env.get(key, "1" if key.endswith("INFERENCE") else "0") not in {"0", "1"}:
            raise ValueError(f"{key} must be 0 or 1")
    if env.get("FALSIFY_WEB_MODE", "local") not in {"local", "recorded"}:
        raise ValueError("FALSIFY_WEB_MODE must be local or recorded")
    env.setdefault("FALSIFY_API_URL", f"http://127.0.0.1:{ports[0]}")
    env.setdefault("FALSIFY_WEB_ORIGIN", f"http://localhost:{ports[1]}")
    parsed_origin = urlsplit(env["FALSIFY_WEB_ORIGIN"])
    if (
        parsed_origin.scheme != "http"
        or parsed_origin.hostname not in {"localhost", "127.0.0.1"}
        or parsed_origin.port != ports[1]
        or parsed_origin.path
        or parsed_origin.query
        or parsed_origin.fragment
        or parsed_origin.username is not None
    ):
        raise ValueError("FALSIFY_WEB_ORIGIN must be a loopback HTTP origin for WEB_PORT")
    if env["FALSIFY_API_URL"] != f"http://127.0.0.1:{ports[0]}":
        raise ValueError("For native startup, FALSIFY_API_URL must match http://127.0.0.1:API_PORT")
    for key in ("SIE_BASE_URL", "OLLAMA_BASE_URL"):
        if key in env:
            endpoint = urlsplit(env[key])
            if (
                endpoint.scheme not in {"http", "https"}
                or not endpoint.hostname
                or endpoint.username
            ):
                raise ValueError(f"{key} must be an HTTP(S) service URL without credentials")
    data = Path(env.get("FALSIFY_WEB_DATA", ".falsify/web")).expanduser()
    if not data.is_absolute():
        data = ROOT / data
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    env["FALSIFY_WEB_DATA"] = str(data)
    return env, ports[0], ports[1]


def check_install(env: dict[str, str]) -> None:
    if not (WEB / "node_modules" / ".bin" / "next").is_file():
        raise ValueError("Frontend dependencies are missing. Run ./scripts/install.sh")
    subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import uvicorn, z3; from apps.api.main import create_app; "
                "assert callable(create_app); assert str(z3.simplify(z3.IntVal(1)+1)) == '2'"
            ),
        ],
        cwd=ROOT,
        env=env,
        check=True,
        timeout=15,
    )
    subprocess.run(
        [str(Path(sys.executable).with_name("falsify")), "--help"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        check=True,
        timeout=15,
    )


def port_available(port: int) -> None:
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind(("127.0.0.1", port))
        except OSError as exc:
            raise ValueError(
                f"Port {port} is unavailable. Stop its listener or set API_PORT and WEB_PORT."
            ) from exc


def stop_group(process: subprocess.Popen[bytes], sig: signal.Signals) -> None:
    try:
        os.killpg(process.pid, sig)
    except ProcessLookupError:
        pass


def start(env: dict[str, str], api_port: int, web_port: int) -> int:
    port_available(api_port)
    port_available(web_port)
    processes: list[subprocess.Popen[bytes]] = []
    probe = build_opener(ProxyHandler({}))
    stopping = False

    def interrupt(_kind: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    commands = (
        (
            ROOT,
            [
                sys.executable,
                "-m",
                "uvicorn",
                "apps.api.main:create_app",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                str(api_port),
            ],
        ),
        (
            WEB,
            [
                str(WEB / "node_modules" / ".bin" / "next"),
                "dev",
                "--hostname",
                "127.0.0.1",
                "--port",
                str(web_port),
            ],
        ),
    )
    try:
        for directory, command in commands:
            if stopping:
                return 0
            processes.append(
                subprocess.Popen(command, cwd=directory, env=env, start_new_session=True)
            )
        deadline = time.monotonic() + 45
        while not stopping:
            for process in processes:
                if process.poll() is not None:
                    raise ValueError(f"A workspace service exited with code {process.returncode}")
            try:
                with probe.open(
                    f"http://127.0.0.1:{web_port}/api/v1/providers", timeout=10
                ) as result:
                    providers = json.load(result)
                break
            except (OSError, URLError):
                if time.monotonic() >= deadline:
                    raise ValueError(
                        "Workspace did not become ready. Check the service logs."
                    ) from None
                time.sleep(0.3)
        else:
            return 0
        print(
            f"Workspace {env['FALSIFY_WEB_ORIGIN']}  ·  API {env['FALSIFY_API_URL']}/docs",
            flush=True,
        )
        print(
            "SIE: {}  ·  Ollama: {}  ·  Docker: {}  ·  Fixture execution: {}".format(
                "ready" if providers["sie"] else "unavailable or disabled",
                "ready" if providers["ollama"] else "unavailable or disabled",
                providers["docker"],
                "ready" if providers["fixture_execution"] else "unavailable or disabled",
            ),
            flush=True,
        )
        while not stopping:
            for process in processes:
                if process.poll() is not None:
                    raise ValueError(f"A workspace service exited with code {process.returncode}")
            time.sleep(0.2)
        return 0
    finally:
        for process in processes:
            stop_group(process, signal.SIGTERM)
        deadline = time.monotonic() + 5
        for process in processes:
            try:
                process.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                pass
        for process in processes:
            stop_group(process, signal.SIGKILL)
            process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the local Falsify workspace")
    parser.add_argument("command", choices=["start", "check"], nargs="?", default="start")
    parser.add_argument(
        "--offline", action="store_true", help="Disable web inference service calls"
    )
    parser.add_argument(
        "--docker", action="store_true", help="Enable isolated bundled-fixture execution"
    )
    args = parser.parse_args()
    try:
        env, api_port, web_port = configuration(args.offline, args.docker)
        if args.command == "check":
            check_install(env)
            print("Python, Z3, CLI, web imports, dependencies and storage are ready.")
            return 0
        return start(env, api_port, web_port)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Falsify: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
