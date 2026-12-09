#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
uv sync --locked --python 3.12 --extra web --extra sie
npm --prefix apps/web ci --no-audit --no-fund
