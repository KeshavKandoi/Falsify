from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path, PurePosixPath

import httpx

from falsify.execution import FIXTURES
from falsify.repository import EXCLUDED, SUFFIXES, Source
from falsify.requirements import Proposal, prose_requirements
from falsify.store import digest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOTS = {
    "wallet": FIXTURES / "wallet",
    "payments": FIXTURES / "suite" / "development" / "payment_capture",
    "refunds": FIXTURES / "suite" / "development" / "invoice_refund",
    "inventory": FIXTURES / "suite" / "development" / "warehouse_stock",
    "permissions": FIXTURES / "suite" / "heldout" / "record_visibility",
}
NAMES = {
    "wallet": "Wallet arithmetic",
    "payments": "Duplicate payment capture",
    "refunds": "Excess refund",
    "inventory": "Inventory reservations",
    "permissions": "Permission decisions",
}
MAX_DOWNLOAD = 20_000_000
MAX_EXPANDED = 50_000_000
PATTERN = re.compile(
    r"https://github\.com/([a-zA-Z0-9][a-zA-Z0-9-]{0,38})/([\w.-]{1,100}?)(?:\.git)?/?", re.ASCII
)


def github_coordinates(url: str, revision: str) -> tuple[str, str]:
    match = PATTERN.fullmatch(url)
    if (
        not match
        or match[2] in {".", ".."}
        or not re.fullmatch(r"[A-Za-z0-9_.\/-]{1,100}", revision)
    ):
        raise ValueError("Use an HTTPS GitHub repository URL and a branch, tag or commit")
    if any(part in {"", ".", ".."} for part in revision.split("/")):
        raise ValueError("Invalid GitHub revision")
    return match[1], match[2]


def unpack_source(archive: bytes, root: Path) -> None:
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        members = source.infolist()
        if len(members) > 5000 or sum(item.file_size for item in members) > MAX_EXPANDED:
            raise ValueError("Repository snapshot exceeds the import limits")
        total = 0
        for item in members:
            path = PurePosixPath(item.filename)
            parts = path.parts[1:]
            if (
                item.is_dir()
                or path.is_absolute()
                or "\\" in item.filename
                or any(part == ".." for part in path.parts)
                or not parts
                or any(part.startswith(".") or part in EXCLUDED for part in parts)
                or any(word in parts[-1].lower() for word in ("secret", "credential"))
                or path.suffix not in SUFFIXES
                or item.file_size > 131072
                or (item.external_attr >> 16) & 0o170000 == 0o120000
            ):
                continue
            with source.open(item) as stream:
                data = stream.read(131073)
            total += len(data)
            if total > 8_000_000 or len(data) > 131072:
                raise ValueError("Repository exceeds the indexed text limits")
            file = root.joinpath(*parts)
            file.parent.mkdir(parents=True, exist_ok=True)
            if file.exists():
                raise ValueError("Repository archive contains a duplicate file")
            file.write_bytes(data)


def download(url: str, revision: str, root: Path) -> tuple[str, str]:
    from urllib.parse import quote

    owner, name = github_coordinates(url, revision)
    with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
        response = client.get(
            f"https://api.github.com/repos/{owner}/{name}/commits/{quote(revision, safe='')}"
        )
        response.raise_for_status()
        sha = response.json()["sha"]
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("GitHub returned an invalid revision")
        data = bytearray()
        with client.stream(
            "GET", f"https://codeload.github.com/{owner}/{name}/zip/{sha}"
        ) as archive:
            archive.raise_for_status()
            for chunk in archive.iter_bytes():
                if len(data) + len(chunk) > MAX_DOWNLOAD:
                    raise ValueError("GitHub download exceeds 20 MB")
                data.extend(chunk)
    root.mkdir(parents=True)
    unpack_source(bytes(data), root)
    return f"{owner}/{name}", sha


def discover_prose(sources: list[Source]) -> list[Proposal]:
    proposals = prose_requirements(sources)
    covered = {item.source for item in proposals}
    for source in sources:
        if not source.path.endswith(".md") or source.path in covered:
            continue
        prefix = source.text.partition("```falsify")[0]
        if len(prefix) == len(source.text):
            continue
        for match in re.finditer(r"(?m)(?:^|\n\n)([^\n#`][^\n]*(?:\n(?!\n)[^\n]+)*)", prefix):
            raw = match[1].strip()
            if not 20 <= len(raw) <= 1200 or raw.startswith(("#", "`")):
                continue
            text = " ".join(raw.split())
            line = prefix.count("\n", 0, match.start(1)) + 1
            proposals.append(Proposal(digest((source.path, text))[:16], source.path, line, text))
            if len(proposals) >= 40:
                return proposals
    return proposals
