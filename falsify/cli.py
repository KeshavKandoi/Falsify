"""Command-line entry points."""

from __future__ import annotations

import ast
import asyncio
import importlib.util
import json
import os
import shlex
import shutil
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from .audit import Config, replay, run
from .contracts import compile_contract
from .execution import FIXTURES, IMAGE
from .inference import (
    OLLAMA_MODEL,
    PROVIDER_ERRORS,
    models,
    ollama_models,
    propose_contracts,
    sie_client,
)
from .repository import discover, index, ingest
from .store import load, output_root

app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)
console = Console(highlight=False)
errors = Console(stderr=True, markup=False)


class Investigation(StrEnum):
    HYBRID = "hybrid"
    LEXICAL = "lexical"
    SEMANTIC = "semantic"


class Strategy(StrEnum):
    ADAPTIVE = "adaptive"
    FIXED = "fixed"
    SYMBOLIC = "symbolic"
    BOUNDARY = "boundary"
    PROPERTY = "property"
    STATEFUL = "stateful"


@contextmanager
def command() -> Iterator[None]:
    try:
        yield
    except typer.Exit:
        raise
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, sqlite3.Error) as exc:
        errors.print(f"Falsify: {exc}")
        raise typer.Exit(3) from exc


def emit(report: dict[str, Any], json_output: bool) -> None:
    if json_output:
        typer.echo(json.dumps(report, indent=2))
        return
    console.print("[bold]FALSIFY[/bold]  Don't review code. Challenge it.")
    table = Table("Requirement", "Strategy", "Result", "Case")
    for row in report["requirements"]:
        table.add_row(
            Text(str(row.get("requirement", row["source"]))),
            Text(
                " → ".join(
                    step["strategy"]
                    for step in row.get("events", [])
                    if step["strategy"] != "numeric_reduction"
                )
            ),
            row["status"],
            Text(str(row.get("case", row.get("reason", "")))),
        )
    console.print(table)
    inference = report["inference"]
    if inference:
        successful = [event for event in inference if "seconds" in event]
        console.print(
            Text(
                f"Inference: {len(successful)} successful requests, "
                f"{sum(event['seconds'] for event in successful):.2f}s"
            )
        )
    if "contract_proposal" in report:
        draft = report["contract_proposal"]
        console.print(
            Text(f"Ollama draft: {draft['model']} ({draft['seconds']:.2f}s), awaiting review")
        )
    for row in report["requirements"]:
        if "case" in row:
            command_line = ["falsify", "reproduce", row["case"], "--output", report["output"]]
            if report["configuration"]["trusted_local"]:
                command_line.append("--trusted-local")
            console.print(Text(f"{row['inputs']} returned {row['actual']!r}"))
            console.print(Text(shlex.join(command_line)), soft_wrap=True)


def exit_status(report: dict[str, Any]) -> int:
    statuses = {row["status"] for row in report["requirements"]}
    if "CONFIRMED_VIOLATION" in statuses:
        return 1
    if "EXECUTION_ERROR" in statuses:
        return 3
    if not statuses or statuses & {"INCONCLUSIVE", "UNSUPPORTED", "AMBIGUOUS_SPECIFICATION"}:
        return 2
    return 0


@app.command()
def audit(
    repository: Path,
    strategy: Strategy = Strategy.ADAPTIVE,
    max_examples: Annotated[int, typer.Option(min=1, max=10000)] = 100,
    max_paths: Annotated[int, typer.Option(min=1, max=256)] = 64,
    timeout: Annotated[float, typer.Option(min=1, max=600)] = 30,
    offline: Annotated[bool, typer.Option("--offline/--sie")] = True,
    trusted_local: bool = False,
    ollama: bool = False,
    contracts: str | None = None,
    investigation: Investigation = Investigation.HYBRID,
    max_targets: Annotated[int | None, typer.Option(min=1, max=128)] = None,
    output: Path | None = None,
    json_output: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Verify explicit contracts against supported Python definitions."""
    with command():
        if trusted_local:
            errors.print("Trusted-local mode runs bundled fixture definitions on this host.")
        report = run(
            repository,
            output or output_root(),
            Config(
                strategy,
                max_examples,
                max_paths,
                timeout,
                offline,
                trusted_local,
                ollama,
                max_targets,
                investigation,
            ),
            contract_source=contracts,
        )
        emit(report, json_output)
        raise typer.Exit(exit_status(report))


@app.command("index")
def index_cmd(repository: Path) -> None:
    """Print a source manifest and syntactic call edges."""
    with command():
        sources = ingest(repository.resolve())
        symbols, graph = index(sources)
        typer.echo(
            json.dumps(
                {
                    "files": [{"path": source.path, "sha256": source.digest} for source in sources],
                    "symbols": {
                        name: {"file": symbol.source.path, "line": symbol.node.lineno}
                        for name, symbol in symbols.items()
                    },
                    "edges": list(graph.edges),
                },
                indent=2,
            )
        )


@app.command()
def extract(repository: Path, prose: bool = False, sie: bool = False) -> None:
    """Discover explicit contracts or propose prose requirements for review."""
    from .requirements import enrich, prose_requirements

    with command():
        sources = ingest(repository.resolve())
        if prose or sie:
            proposals = prose_requirements(sources)
            if sie:
                try:
                    records = asyncio.run(enrich(proposals))
                except PROVIDER_ERRORS as exc:
                    raise ValueError(f"SIE prose extraction failed: {type(exc).__name__}") from exc
            else:
                records = [asdict(proposal) for proposal in proposals]
            typer.echo(json.dumps(records, indent=2))
        else:
            typer.echo(
                json.dumps(
                    [
                        {"source": source, "line": line, "contract": raw}
                        for source, line, raw in discover(sources)
                    ],
                    indent=2,
                )
            )


@app.command("compile")
def compile_cmd(repository: Path) -> None:
    """Print the typed contract representation as JSON."""
    with command():
        typer.echo(
            json.dumps(
                [
                    {"source": source, **asdict(compile_contract(raw, line))}
                    for source, line, raw in discover(ingest(repository.resolve()))
                ],
                indent=2,
            )
        )


@app.command()
def reproduce(case_id: str, output: Path | None = None, trusted_local: bool = False) -> None:
    """Replay a content-addressed case in a fresh interpreter."""
    with command():
        if trusted_local:
            errors.print("Trusted-local mode runs bundled fixture definitions on this host.")
        case = load(output or output_root(), case_id)
        typer.echo(
            json.dumps(
                {"case": case_id, "status": "REPRODUCED", "actual": replay(case, trusted_local)}
            )
        )


class ReportFormat(StrEnum):
    JSON = "json"
    MARKDOWN = "markdown"
    SARIF = "sarif"


@app.command()
def report(format: ReportFormat = ReportFormat.JSON, output: Path | None = None) -> None:
    """Render the last audit."""
    with command():
        record = load(output or output_root())
        if format == ReportFormat.MARKDOWN:
            typer.echo("# Falsify audit\n")
            typer.echo(f"Revision `{record['revision']}`\n")
            typer.echo("| Requirement | Result | Case |\n| --- | --- | --- |")
            for row in record["requirements"]:
                title = row.get("requirement", row["source"]).replace("|", "\\|")
                typer.echo(f"| {title} | {row['status']} | {row.get('case', '')} |")
        elif format == ReportFormat.SARIF:
            results = [
                {
                    "ruleId": row["id"],
                    "level": "error",
                    "message": {"text": row["requirement"]},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": row["implementation"]},
                                "region": {"startLine": row["implementation_line"]},
                            }
                        }
                    ],
                    "properties": {"case": row["case"]},
                }
                for row in record["requirements"]
                if row["status"] == "CONFIRMED_VIOLATION"
            ]
            typer.echo(
                json.dumps(
                    {
                        "version": "2.1.0",
                        "runs": [{"tool": {"driver": {"name": "Falsify"}}, "results": results}],
                    },
                    indent=2,
                )
            )
        else:
            typer.echo(json.dumps(record, indent=2))


async def catalog() -> list[dict[str, Any]]:
    async with asyncio.timeout(3), sie_client(3) as client:
        return list(await client.list_models())


@app.command()
def doctor() -> None:
    """Check installed dependencies and local service availability."""
    diagnostics: dict[str, Any] = {
        "python": {"version": sys.version.split()[0], "compatible": sys.version_info >= (3, 12)},
        "z3": importlib.util.find_spec("z3") is not None,
        "hypothesis": importlib.util.find_spec("hypothesis") is not None,
        "docker": "Install Docker and start the daemon",
    }
    if shutil.which("docker"):
        try:
            check = subprocess.run(
                ["docker", "image", "inspect", IMAGE],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=4,
                check=False,
            )
            diagnostics["docker"] = "ready" if not check.returncode else check.stderr.strip()
        except (OSError, subprocess.SubprocessError) as exc:
            diagnostics["docker"] = str(exc)
    try:
        model = os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
        installed = ollama_models()
        diagnostics["ollama"] = {
            "installed": installed,
            "configured": model,
            "available": model in installed,
        }
    except PROVIDER_ERRORS as exc:
        diagnostics["ollama"] = {"available": False, "error": type(exc).__name__}
    try:
        available = asyncio.run(catalog())
        diagnostics["sie"] = {"configured": models(), "catalog": available}
    except PROVIDER_ERRORS as exc:
        diagnostics["sie"] = {
            "configured": models(),
            "available": False,
            "error": type(exc).__name__,
        }
    typer.echo(json.dumps(diagnostics, indent=2))


@app.command()
def demo(
    trusted_local: Annotated[bool, typer.Option("--trusted-local/--docker")] = True,
    sie: bool = False,
    live: Annotated[bool, typer.Option("--live/--offline")] = True,
    output: Path | None = None,
    json_output: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Run the wallet workflow, optionally requiring both live inference providers."""
    from .demo import live_demo

    with command():
        if live:
            record = live_demo(output or output_root())
            emit(record, json_output)
            raise typer.Exit(exit_status(record))
        if trusted_local:
            errors.print("Trusted-local mode runs bundled wallet fixtures on this host.")
        record = run(
            FIXTURES / "wallet",
            output or output_root(),
            Config(offline=not sie, trusted_local=trusted_local),
        )
        emit(record, json_output)
        raise typer.Exit(exit_status(record))


@app.command()
def benchmark(
    output: Path | None = None, sie: bool = False, ollama: bool = False, mutation: bool = False
) -> None:
    """Compare verification, semantic retrieval, and optional local model review."""
    from .benchmark import measure

    with command():
        typer.echo(
            json.dumps(
                measure(output or output_root(), sie=sie, ollama=ollama, mutation=mutation),
                indent=2,
            )
        )


@app.command()
def mutate(
    repository: Path,
    max_mutants: Annotated[int, typer.Option(min=1, max=100)] = 10,
    timeout: Annotated[float, typer.Option(min=2, max=600)] = 60,
    output: Path | None = None,
    target: str | None = None,
) -> None:
    """Measure how many pure-function mutants the reviewed contracts can distinguish."""
    from .mutation import check_mutants

    with command():
        directory = (output or output_root()) / "mutation"
        result = check_mutants(repository, directory, max_mutants, timeout, target)
        record = json.dumps(result, indent=2)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "summary.json").write_text(record + "\n", encoding="utf-8")
        typer.echo(record)
        if any(mutant["status"] == "EXECUTION_ERROR" for mutant in result["mutants"]):
            raise typer.Exit(3)
        if not result["denominator"]:
            raise typer.Exit(2)


@app.command()
def propose(
    repository: Path,
    source: Annotated[str, typer.Option()],
    target: Annotated[str, typer.Option()],
) -> None:
    """Ask local Ollama for a draft contract without changing existing specifications."""
    with command():
        sources = ingest(repository.resolve())
        document = next(
            (item for item in sources if item.path == source and item.path.endswith(".md")), None
        )
        symbols, _ = index(sources)
        symbol = symbols.get(target)
        if document is None or symbol is None:
            raise ValueError("Use an indexed Markdown source and exact function target")
        args = ast.unparse(symbol.node.args)
        annotation = (
            ast.unparse(symbol.node.returns) if symbol.node.returns is not None else "unknown"
        )
        model = os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
        try:
            draft = propose_contracts(document.text, [f"{target}({args}) -> {annotation}"], model)
        except PROVIDER_ERRORS as exc:
            raise ValueError(f"Ollama draft failed: {exc}") from exc
        typer.echo(json.dumps(draft, indent=2))
