#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
fixture_override="${FALSIFY_WEB_FIXTURES:-}"
if [ -f .env ]; then
    set -a
    . ./.env
    set +a
fi
if [ -n "$fixture_override" ]; then
    export FALSIFY_WEB_FIXTURES="$fixture_override"
fi
export FALSIFY_API_URL="${FALSIFY_API_URL:-http://127.0.0.1:${API_PORT:-8000}}"
export FALSIFY_WEB_ORIGIN="${FALSIFY_WEB_ORIGIN:-http://localhost:3000}"
uv run --no-sync uvicorn apps.api.main:create_app --factory --host 127.0.0.1 --port "${API_PORT:-8000}" &
api_pid=$!
trap 'kill "$api_pid" "$web_pid" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
(cd apps/web && exec ./node_modules/.bin/next dev --hostname 127.0.0.1) &
web_pid=$!
printf 'Workspace: %s\nAPI: %s/health\n' "$FALSIFY_WEB_ORIGIN" "$FALSIFY_API_URL"
wait "$web_pid"
