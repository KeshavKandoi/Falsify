#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
output="$(mktemp -d "${TMPDIR:-/tmp}/falsify-demo.XXXXXX")"
demo_status=0
uv run --no-sync falsify demo --docker "$@" --json --output "$output" > "$output/demo.json" || demo_status=$?
if [ "$demo_status" -ne 1 ]; then
    printf 'Expected demo exit 1, got %s. Artifacts: %s\n' "$demo_status" "$output" >&2
    exit 3
fi
case_id="$(uv run --no-sync python - "$output/demo.json" <<'PY'
import json
import sys
from pathlib import Path

record = json.loads(Path(sys.argv[1]).read_text())
case, = [row for row in record["requirements"] if row["status"] == "CONFIRMED_VIOLATION"]
assert case["target"] == "wallet.withdraw"
assert case["inputs"] == {"balance": 0, "amount": -1}
assert case["actual"] == 1
print(case["case"])
PY
)"
uv run --no-sync falsify reproduce "$case_id" --output "$output"
printf 'Evidence: %s\n' "$output"
