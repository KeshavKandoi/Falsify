"""Bounded, static repository ingestion and symbol indexing."""

from __future__ import annotations

import ast
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
from pathspec import GitIgnoreSpec

EXCLUDED = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "build",
    "dist",
    "__pycache__",
    "secrets",
    "credentials",
    ".aws",
    ".ssh",
    ".codex",
    ".agents",
}
SUFFIXES = {".md", ".py", ".contract", ".toml", ".yaml", ".yml", ".json"}


@dataclass(frozen=True)
class Source:
    path: str
    digest: str
    text: str


def ingest(root: Path) -> list[Source]:
    if not root.is_dir():
        raise ValueError(f"Repository directory unavailable: {root}")
    sources: list[Source] = []
    total = 0
    visited = 0
    for directory, dirs, files in os.walk(root):
        path = Path(directory)
        dirs[:] = sorted(
            name
            for name in dirs
            if name not in EXCLUDED and not name.startswith(".") and not (path / name).is_symlink()
        )
        specs = []
        for parent in reversed((path, *path.parents)):
            if not parent.is_relative_to(root):
                continue
            ignore = parent / ".gitignore"
            if ignore.is_file() and not ignore.is_symlink() and ignore.stat().st_size <= 65536:
                specs.append(
                    (
                        parent,
                        GitIgnoreSpec.from_lines(
                            ignore.read_text(encoding="utf-8", errors="replace").splitlines()
                        ),
                    )
                )
        for name in sorted(files):
            visited += 1
            if visited > 20000:
                raise ValueError("Repository entry budget exceeded")
            file = path / name
            if (
                name.startswith(".")
                or any(word in name.lower() for word in ("secret", "credential"))
                or file.suffix not in SUFFIXES
                or file.is_symlink()
                or not file.is_file()
            ):
                continue
            ignored = False
            for parent, spec in specs:
                matched = spec.check_file(file.relative_to(parent).as_posix()).include
                if matched is not None:
                    ignored = matched
            if ignored:
                continue
            with file.open("rb") as stream:
                raw = stream.read(131073)
            if len(raw) > 131072 or b"\0" in raw:
                continue
            total += len(raw)
            if total > 8_000_000:
                raise ValueError("Repository text budget exceeded")
            try:
                text = raw.decode()
            except UnicodeDecodeError:
                continue
            sources.append(
                Source(file.relative_to(root).as_posix(), hashlib.sha256(raw).hexdigest(), text)
            )
    return sources


@dataclass(frozen=True)
class Symbol:
    module: str
    source: Source
    node: ast.FunctionDef

    @property
    def name(self) -> str:
        return f"{self.module}.{self.node.name}"

    @property
    def body(self) -> str:
        return ast.get_source_segment(self.source.text, self.node) or ""


def index(sources: list[Source]) -> tuple[dict[str, Symbol], nx.DiGraph]:
    symbols: dict[str, Symbol] = {}
    graph: nx.DiGraph[str] = nx.DiGraph()
    ambiguous: set[str] = set()
    for source in sources:
        if not source.path.endswith(".py"):
            continue
        module = ".".join(Path(source.path).with_suffix("").parts)
        if module.endswith(".__init__"):
            module = module.removesuffix(".__init__")
        try:
            tree = ast.parse(source.text, filename=source.path)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                symbol = Symbol(module, source, node)
                if symbol.name in symbols:
                    ambiguous.add(symbol.name)
                symbols[symbol.name] = symbol
    for name in ambiguous:
        del symbols[name]
    graph.add_nodes_from(symbols)
    for name, symbol in symbols.items():
        for item in ast.walk(symbol.node):
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name):
                target = f"{symbol.module}.{item.func.id}"
                if target in symbols:
                    graph.add_edge(name, target, certainty="syntactic")
    return symbols, graph


def discover(sources: list[Source]) -> list[tuple[str, int, str]]:
    contracts = []
    for source in sources:
        if source.path.endswith(".contract"):
            contracts.append((source.path, 1, source.text))
        if source.path.endswith(".md"):
            code: list[str] | None = None
            start = 0
            for line, text in enumerate(source.text.splitlines(), 1):
                if text.strip() == "```falsify" and code is None:
                    code, start = [], line + 1
                elif text.strip() == "```" and code is not None:
                    contracts.append((source.path, start, "\n".join(code)))
                    code = None
                elif code is not None:
                    code.append(text)
    return contracts
