# Local setup

## Native workspace

Use macOS or Linux with Node.js 22 or newer, npm, uv, and Python 3.12. The installer uses an existing Python 3.12 or lets uv provision it. On Windows, run the Linux commands in WSL2 with the repository on the Linux filesystem. Native Windows is unverified.

```sh
./scripts/install.sh
./scripts/start.sh --offline
```

The web UI listens at http://localhost:3000 and FastAPI at http://127.0.0.1:8000. Set API_PORT or WEB_PORT on the command line or in a root .env to avoid conflicts. Variables already exported in the shell override .env. The API keeps workspace records and artifacts under .falsify/web by default. Press Ctrl+C in the launcher terminal to stop both services.

- **Offline.** Browse recorded evidence and benchmarks, review bundled contracts, or run the offline CLI demo. Web inference calls are disabled with --offline. A GitHub import still requires internet access.
- **Local inference.** Start Ollama and SIE independently and launch with ./scripts/start.sh. Check installed models and Docker status with uv run --no-sync falsify doctor.
- **Docker fixtures.** Start Docker, run docker pull python:3.12-slim, and launch with ./scripts/start.sh --docker. Add --offline for deterministic runs with no inference requests. Only bundled fixtures are executable through the web interface.

Copy .env.example to .env if you need overrides. The launcher accepts simple KEY=value assignments and quoted values. The CLI uses exported variables. Keep provider credentials local and never commit the .env file.

## Local containers

```sh
docker compose up --build
docker compose down
```

Compose runs the recorded-only FastAPI profile and a built Next.js frontend. The web port binds to loopback. The API stays on the Compose network and uses disposable SQLite storage. The Compose profile serves the committed fixture evidence and benchmark reports. For persistent contract review, local inference or fixture execution, use the native workspace. The Compose configuration has no Docker socket mount or nested execution.

## Inference and resources

Run Ollama and SIE natively, especially on Apple Silicon. Install model weights explicitly when needed. The tested Qwen tag is qwen2.5-coder:7b, which uses about 4.7 GB of disk. Local live verification was exercised on Apple Silicon with 16 GB unified memory. Memory use depends on the inference models and context size. Offline browsing and the offline CLI do not load model weights.

```sh
ollama pull qwen2.5-coder:7b
uv venv --python 3.12 .sie-venv
uv pip install --python .sie-venv/bin/python 'sie-server[local]'
PATH="$PWD/.sie-venv/bin:$PATH" ./scripts/serve-sie.sh
```
