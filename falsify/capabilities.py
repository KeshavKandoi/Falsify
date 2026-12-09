from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from typing import Any

from .execution import IMAGE
from .inference import OLLAMA_MODEL, PROVIDER_ERRORS, models, ollama_models, sie_client


def docker_status() -> str:
    if not shutil.which("docker"):
        return "Docker CLI missing"
    try:
        daemon = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            timeout=3,
            check=False,
        )
        if daemon.returncode:
            return "Docker daemon unavailable"
        image = subprocess.run(
            ["docker", "image", "inspect", IMAGE],
            capture_output=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "Docker check failed"
    return "ready" if not image.returncode else f"Run docker pull {IMAGE}"


def ollama_status() -> dict[str, Any]:
    model = os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
    try:
        installed = ollama_models()
        return {"installed": installed, "configured": model, "available": model in installed}
    except PROVIDER_ERRORS as exc:
        return {"configured": model, "available": False, "error": type(exc).__name__}


async def sie_status() -> dict[str, Any]:
    configured = models()
    try:
        async with asyncio.timeout(3), sie_client(3) as client:
            catalog = list(await client.list_models())
        names = {model["name"] for model in catalog}
        missing = [
            configured[role] for role in ("encode", "score") if configured[role] not in names
        ]
        return {
            "configured": configured,
            "catalog": catalog,
            "available": not missing,
            "missing": missing,
        }
    except PROVIDER_ERRORS as exc:
        return {"configured": configured, "available": False, "error": type(exc).__name__}
