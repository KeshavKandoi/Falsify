# Falsify

**Don't review code. Challenge it.**

[![Checks](https://github.com/KeshavKandoi/Falsify/actions/workflows/ci.yml/badge.svg)](https://github.com/KeshavKandoi/Falsify/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Falsify is a local-first tool for checking reviewed behavior against Python implementations. Write a contract, search for a counterexample, and replay the result to get evidence and a regression test. Use the terminal or the browser workspace.

![Falsify workspace showing the recorded wallet counterexample](docs/screenshots/workspace.png)

[Quickstart](#quickstart) · [Features](#features) · [Architecture](#architecture) · [Benchmarks](#benchmarks) · [Documentation](#documentation) · [Contributing](#contributing)

## Quickstart

```sh
git clone https://github.com/KeshavKandoi/Falsify.git
cd Falsify
./scripts/install.sh
./scripts/start.sh --offline
```

Open <http://localhost:3000>. Press Ctrl+C in the launcher terminal to stop both services.

**Requirements.** macOS or Linux, Node.js 22+, npm, uv, and Python 3.12. uv can provision Python 3.12 during installation. Windows users can use the Linux instructions in WSL2. Docker is optional for browsing and required for fresh web fixture execution. Ollama and Superlinked SIE are optional. Live inference was exercised on Apple Silicon with 16 GB of unified memory. The tested Qwen model uses about 4.7 GB of disk. [Local configuration and resource notes](docs/local-setup.md)

## Features

- Review typed invariants, explore supported Python paths with Z3, and search scalar inputs or bounded state transitions with Hypothesis.
- Reproduce confirmed violations in independent processes, download a Pytest regression, or export JSON and SARIF.
- Use mutation analysis to find specification gaps, and use optional local inference for draft contracts and semantic investigation ordering.
- Browse benchmark results, inspect source and dependency graphs, and watch activity emitted by actual fixture jobs.

## Web workspace

Connect a bundled fixture or index a public GitHub snapshot for read-only review. Validate and explicitly approve the exact contract before running a bundled fixture. The browser labels recorded evidence separately from fresh audit results.

| Mode | Start command | What is available |
| --- | --- | --- |
| Offline | `./scripts/start.sh --offline` | Recorded evidence, benchmarks, source and contract review |
| Local inference | `./scripts/start.sh` | Draft generation with Ollama and SIE-assisted investigation when configured models are available |
| Docker fixtures | `./scripts/start.sh --offline --docker` | Fresh deterministic verification, replay, mutation and regression generation for bundled fixtures |

Start Docker and run `docker pull python:3.12-slim` before enabling fixture execution. To combine Docker with live inference, omit `--offline`. Native startup uses SQLite under `.falsify/web`. The [local Compose profile](docs/local-setup.md#local-containers) serves the recorded interface without a Docker socket mount.

## CLI

Use the locked checkout or install just the CLI from this repository:

```sh
uv sync --locked --python 3.12 --extra sie
uv run --no-sync falsify doctor
uv run --no-sync falsify demo --offline
```

```sh
uv tool install --python 3.12 'falsify @ git+https://github.com/KeshavKandoi/Falsify.git'
falsify --help
```

The name `falsify` on PyPI belongs to a different project. Use this repository or a wheel built from this checkout. [PyPI project listing](https://pypi.org/project/falsify/)

Other commands include `falsify compile`, `falsify audit`, `falsify mutate`, `falsify benchmark`, and `falsify reproduce`. For a fresh demo with Docker and independent replay, run `./scripts/reproduce-demo.sh --offline`. Start the inference services and omit `--offline` for the live demo.

## Confirmed counterexample

The wallet contract says invalid withdrawals preserve the balance. A withdrawal of `-1` from a balance of `0` must return `0`. The faulty function returned `1`, and an independent replay observed the same result. The regression asserts the reviewed obligation on those inputs. The demo exits with status `1` when it finds this intentional violation. [Recorded evidence and reproduction instructions](docs/demo/README.md)

## Specification DSL

```falsify
contract wallet.withdraw:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
  ensures amount > 0 and amount <= balance implies result == balance - amount
  ensures result >= 0
```

A domain narrows the modeled inputs. An `ensures` clause states an obligation. The DSL supports typed integer, boolean and ASCII-string expressions, bounded scalar state transitions with `sequence`, and explicit `raises ValueError when …` obligations. [Verification semantics](docs/verification.md)

## Architecture

```mermaid
flowchart LR
  Web[Next.js workspace] --> API[FastAPI and SQLite]
  API --> Engine[Falsify engine]
  CLI --> Engine
  Engine --> Solver[Z3, boundary search, Hypothesis]
  Engine --> Replay[Isolated replay and evidence]
  Engine --> SIE[Optional SIE]
  API --> Ollama[Optional Ollama]
```

Superlinked SIE embeds and reranks code candidates. Hybrid investigation combines semantic and lexical ranking with explicit bindings, coverage, branch complexity, and bounded exploration. Ollama drafts contracts from source requirements. Users approve the exact contract version separately. [Local inference setup](docs/local-setup.md#inference-and-resources) · [Architecture details](docs/architecture.md)

## Benchmarks

| Verification on 21 paired fixtures | Defects found | False positives |
| --- | ---: | ---: |
| Adaptive | 21/21 | 0 |
| Fixed mixed | 21/21 | 0 |
| Fixed symbolic | 12/21 | 0 |
| Qwen code review | 15/21 | 6 |

All 21 adaptive confirmations replayed. After two equal-budget held-out rounds, hybrid investigation found 11/11 defects, lexical found 6/11 and SIE rank-only found 4/11. Held-out retrieval Recall@5 was 86.4% lexical and 95.5% with SIE embedding fusion. The wallet mutation run killed 4/4 eligible mutants and excluded one proven equivalent mutant. These synthetic fixtures exercise the supported model. [Raw benchmark results](benchmarks/live-results.json) · [Mutation results](benchmarks/mutation-readiness.json) · [Methodology](benchmarks/README.md)

## Security and supported scope

Falsify models standalone allowlisted Python functions, bounded scalar state transitions, and explicit exception contracts. Application startup, mutable external state, concurrency, and arbitrary dependency execution remain outside the model. A bounded search without a counterexample is distinct from a proof within the model. The web runner executes bundled fixtures only. Public GitHub imports are read-only and use bounded downloads. [Security boundaries](docs/security.md)

## Documentation

[Local setup](docs/local-setup.md) · [API](docs/api.md) · [Architecture](docs/architecture.md) · [Verification](docs/verification.md) · [Counterexample Lab screenshot](docs/screenshots/counterexample.png) · [Release notes](RELEASE_NOTES.md)

## Development

```sh
uv run --no-sync pytest
uv run --no-sync ruff check .
uv run --no-sync mypy falsify apps/api scripts/local_web.py
npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web test
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for integration, Playwright, and build commands.

## Contributing

Open an issue with a minimal fixture, its intended contract, and actual output. For vulnerabilities, follow [SECURITY.md](SECURITY.md).

## License

Falsify is available under the [MIT license](LICENSE).
