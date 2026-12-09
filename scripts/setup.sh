#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
printf 'Platform %s %s\n' "$(uname -s)" "$(uname -m)"
if ! command -v uv >/dev/null 2>&1; then
    printf '%s\n' 'Install uv from https://docs.astral.sh/uv/getting-started/installation/'
    exit 3
fi
uv sync --locked --python 3.12 --extra sie
uv run --no-sync falsify doctor
status=0
uv run --no-sync falsify demo --offline || status=$?
if [ "$status" -ne 1 ]; then
    printf 'Fixture smoke test expected exit 1, got %s\n' "$status" >&2
    exit 3
fi
