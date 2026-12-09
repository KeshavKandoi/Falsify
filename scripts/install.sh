#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
os="$(uname -s)"
arch="$(uname -m)"
printf 'Installing Falsify on %s (%s)\n' "$os" "$arch"
case "$os" in
    Darwin|Linux) ;;
    *) printf '%s\n' 'Use macOS, Linux, or a Linux distribution in WSL2.' >&2; exit 1 ;;
esac
for tool in uv node npm; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Install %s, then rerun ./scripts/install.sh.\n' "$tool" >&2
        exit 1
    fi
done
node -e 'if(Number(process.versions.node.split(".")[0])<22) { console.error("Node.js 22 or newer is required"); process.exit(1) }'
if command -v python3 >/dev/null 2>&1; then python3 --version; fi
printf 'Managed Python: %s\n' "$(uv python find 3.12 2>/dev/null || printf '%s' 'uv will provision Python 3.12 during installation')"
for tool in docker ollama; do
    if command -v "$tool" >/dev/null 2>&1; then
        printf '%s CLI found (optional).\n' "$tool"
    else
        printf '%s CLI not installed (optional).\n' "$tool"
    fi
done
./scripts/setup-web.sh
.venv/bin/python scripts/local_web.py check
printf '%s\n' 'Installation complete. Run ./scripts/start.sh and open http://localhost:3000.'
printf '%s\n' 'For Docker fixtures, start Docker and explicitly pull python:3.12-slim. Then run ./scripts/start.sh --docker.'
