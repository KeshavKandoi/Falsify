#!/bin/sh
set -eu
if ! command -v sie-server >/dev/null 2>&1; then
    printf '%s\n' 'Install the local SIE server in a separate Python 3.12 environment.' >&2
    printf '%s\n' 'uv venv --python 3.12 .sie-venv && uv pip install --python .sie-venv/bin/python "sie-server[local]"' >&2
    exit 3
fi
export SIE_TELEMETRY_DISABLED=1
export HF_HUB_DISABLE_TELEMETRY=1
models="${SIE_EMBEDDING_MODEL:-sentence-transformers/all-MiniLM-L6-v2},${SIE_RERANK_MODEL:-cross-encoder/ms-marco-MiniLM-L-6-v2}"
exec sie-server serve --host 127.0.0.1 --no-remote-serving \
    --device "${FALSIFY_SIE_DEVICE:-cpu}" --port "${FALSIFY_SIE_PORT:-8080}" \
    --models "$models" --preload "$models"
