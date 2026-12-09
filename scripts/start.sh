#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ] || [ ! -x apps/web/node_modules/.bin/next ]; then
    printf '%s\n' 'Run ./scripts/install.sh before starting the workspace.' >&2
    exit 1
fi
exec .venv/bin/python scripts/local_web.py "$@"
