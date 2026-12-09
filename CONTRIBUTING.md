# Contributing

Install the Python development dependencies with uv sync --locked --extra web --extra sie, and install frontend dependencies using npm ci in apps/web. Run Ruff, mypy, and Pytest for backend changes. Run npm run lint, npm run typecheck, npm test, and npm run build for frontend changes. Playwright tests require the local API and frontend to be running.

Preserve evidence provenance and keep draft contracts separate from approved versions. Include a fixture and reproducible test for verification behavior changes.
