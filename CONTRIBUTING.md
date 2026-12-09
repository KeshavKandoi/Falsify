# Contributing

Run ./scripts/install.sh from a checkout and ./scripts/start.sh --offline to inspect the workspace. Keep dependencies locked and changes scoped. Preserve public CLI behavior and typed APIs. Add regression coverage for behavioral changes and document any new assumptions.

```sh
uv run --no-sync ruff format --check .
uv run --no-sync ruff check .
uv run --no-sync mypy falsify apps/api scripts/local_web.py
uv run --no-sync pytest
uv build
npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web test
npm --prefix apps/web run build
```

For browser tests, install Chromium using npx playwright install chromium in apps/web. With the workspace running, run npm run e2e there. Enable FALSIFY_E2E_FIXTURES=1 for the Docker workflow. Set FALSIFY_LIVE_SIE=1, FALSIFY_LIVE_OLLAMA=1, and FALSIFY_LIVE_DOCKER=1 for the corresponding Python integration tests when those services are ready.

New verification strategies should return the existing result states, respect execution budgets, and attach concrete evidence for a proposed violation. Exercise the strategy with a narrow fixture and confirm it integrates through falsify audit and replay.

New benchmark fixtures belong in the development or held-out split. Pair correct and defective definitions, document the requirement before encoding it, and keep ground truth confined to the scorer. Update the [benchmark methodology](benchmarks/README.md) if the evaluation changes. Report measured counts and label skipped integrations clearly.

Use the private reporting route in [SECURITY.md](SECURITY.md) for vulnerabilities.
