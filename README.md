# Falsify

[![Checks](https://github.com/KeshavKandoi/Falsify/actions/workflows/ci.yml/badge.svg)](https://github.com/KeshavKandoi/Falsify/actions/workflows/ci.yml)

**Don't review code. Challenge it.**

Falsify turns reviewed behavioral specifications into verification jobs. It searches for counterexamples with Z3, boundary analysis, and Hypothesis, then replays candidate failures in independent Python processes before reporting a confirmed violation. The default live demo uses local Ollama for an unreviewed draft, Superlinked SIE for semantic investigation order, and Docker for execution and replay.

## Install and run

The core requires Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/). No paid keys are required.

```sh
./scripts/setup.sh
uv run --no-sync falsify demo --offline
```

For the live workflow, start Ollama and install `qwen2.5-coder:7b`. This model weighs about 4.7 GB. Start SIE in a separate environment so the project dependencies and inference dependencies remain independent.

```sh
docker pull python:3.12-slim
ollama pull qwen2.5-coder:7b
uv venv --python 3.12 .sie-venv
uv pip install --python .sie-venv/bin/python 'sie-server[local]'
PATH="$PWD/.sie-venv/bin:$PATH" ./scripts/serve-sie.sh
```

With both services running, use a second terminal.

```sh
uv run --no-sync falsify doctor
uv run --no-sync falsify demo --output .falsify/live
# Or run the demo and replay its new case in one command.
./scripts/reproduce-demo.sh
```

The live demo saves the Ollama draft, SIE requests and rankings, audited requirements, and an additional independent replay in `.falsify/live/live-demo.json`. The draft is displayed as unreviewed. Verification uses the bundled wallet contract and prints a replay command. A successful demo returns exit code 1 because it finds a real violation. The faulty withdrawal credits one unit after an invalid request of `-1` from a balance of zero.

The offline demo runs only bundled definitions and requires no model or Docker. To exercise Docker isolation while keeping inference offline, use `falsify demo --offline --docker`.

## Commands

```sh
falsify index ./repository
falsify extract ./repository --prose
falsify extract ./repository --prose --sie
falsify propose ./repository --source README.md --target wallet.withdraw
falsify compile ./repository
falsify audit ./repository --offline --json
falsify audit ./repository --sie --investigation hybrid --max-targets 3
falsify reproduce CASE-... --output .falsify
falsify mutate ./repository --target wallet.withdraw --max-mutants 4
falsify report --format sarif
falsify benchmark --sie --ollama --mutation
```

Use `uv run --no-sync` before these commands when the project environment is inactive. Environment variables in [the configuration example](.env.example) override endpoints and model IDs. Use `--output` or `FALSIFY_OUTPUT` to select an evidence directory. Audits use Docker for counterexample confirmation by default.

## Contracts

Use a `.contract` file or a Markdown code fence with language `falsify`. A contract binds to the exact indexed function and input order.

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

A `domain` clause bounds verification inputs. An `ensures` clause states the obligation. Use `raises ValueError when divisor == 0` to specify that a function raises `ValueError` exactly when the predicate is true. Exception verification accepts an explicit literal `ValueError` raise in a standalone function. Try/except blocks in target code remain outside the model.

A sequence feeds the return value into the named state input. All other inputs form an operation. Falsify searches sequences of up to eight operations, checks the contract at each transition, shrinks the witness, and independently replays the trace to confirm it.

```falsify
contract payment.capture:
  input captures: int
  input event: str
  result int
  sequence captures = 0
  ensures captures > 0 and event == "capture" implies result == captures
```

The compiler supports typed integer, boolean and ASCII-string expressions. It allows integer arithmetic and ordering, equality, boolean connectives, and one top-level implication per clause. Stable requirement IDs link each result to its source text and line.

## How verification works

```mermaid
flowchart LR
    A[Repository snapshot] --> B[Reviewed contracts and Python AST]
    A --> C[Optional Ollama draft for review]
    B --> D[Lexical candidates and targeted call graph]
    D --> E[Optional SIE embedding fusion and reranking]
    B --> F[Typed contract IR]
    F --> G[Adaptive verification scheduler]
    E --> G
    G --> H[Z3 paths, boundaries, or Hypothesis sequences]
    H --> I[Minimized witness]
    I --> J[Independent Docker execution and replay]
    J --> K[SQLite evidence, Pytest regression, JSON and SARIF]
```

The scheduler uses input types, path counts, requirement classification, and verification feedback. It lowers the priority of strategies with inconclusive outcomes and can move from boundary or property testing to symbolic analysis. The fixed mixed mode uses the same tools in a fixed order. `VERIFIED_WITHIN_MODEL` is reserved for a completed symbolic proof under the specified assumptions. Bounded sequence checks and property checks report `NO_COUNTEREXAMPLE_FOUND` when they find no witness.

Superlinked SIE embeds a bounded candidate set, fuses semantic and lexical rankings, then reranks the shortlist. Hybrid investigation combines lexical and SIE ranks, explicit bindings, branch complexity, requirement coverage, and results from earlier audits of the same source snapshot. It reserves bounded slots for least-visited targets. Use the same evidence directory across rounds so the scheduler can use its history. Lexical and semantic modes expose the two rank-only comparisons. Reviewed bindings determine which function a contract applies to. SIE entity extraction for prose proposals is optional and requires a server with the configured extraction model. [Superlinked SDK](https://superlinked.com/docs/integrations)

Ollama returns a schema-constrained draft anchored to a verbatim requirement quote. Falsify parses the draft with the same DSL compiler as reviewed specifications. A draft cannot edit, replace, or weaken an existing contract. Users must explicitly review and author the spec they want to audit. [Ollama generation API](https://docs.ollama.com/api/generate)

Mutation testing first checks the baseline and mutates one AST site at a time in disposable workspaces. Reviewed obligations determine whether a mutant is killed. Sequence-based survivors represent bounded evidence. The report records each requirement's checked and killed mutants, modeled equivalent cases, and unresolved equivalence cases. A surviving behavioral difference can suggest a witness-specific predicate for review. Proven equivalents are excluded from the denominator. Suspected equivalents remain counted until resolved.

## Benchmark and evidence

The benchmark contains 21 pairs across separate development and held-out splits, covering arithmetic, bounds, state transitions, duplicate actions, refunds, inventory, permission decisions, idempotency, validation, rollback, and exceptions. Each verifier sees the source and contracts, while ground-truth labels remain in the scorer. The [benchmark methodology](benchmarks/README.md) explains the fixed mixed and embedding-only ablations.

The [recorded benchmark](benchmarks/live-results.json) found all 21 injected defects with adaptive and fixed mixed verification. All 21 cases replayed and neither mode flagged any of the 21 correct implementations. Symbolic-only verification found 12 of 21 defects. Qwen review found 15 of 21 with six false positives.

| Held-out scheduling policy | Round 1 defects | Defects after two rounds | Target slots used |
| --- | ---: | ---: | ---: |
| Lexical | 6 | 6 | 22 |
| SIE rank only | 4 | 4 | 22 |
| Hybrid with exploration | 4 | 11 | 22 |

Each round uses one slot per held-out fixture and the same verification strategies. Rank-only policies revisit the same functions. Hybrid uses the second round to explore previously deferred targets. The comparison shows a benefit over repeated rank-only scheduling on these fixtures. Held-out Recall@5 for code retrieval was 86.4% lexical and 95.5% with SIE embedding fusion, unchanged by adding the reranker. Development Recall@5 rose from 80% to 90% with reranking.

The [wallet mutation comparison](benchmarks/mutation-readiness.json) went from **1 of 4 killed** to **3 of the same 4 killed** after documenting exact successful debits. The fourth was proven equivalent within the reviewed model. In the expanded five-mutant run, Falsify killed all four eligible mutants and excluded the one equivalent mutant.

See the [fixture specification review](docs/specification-review.md), [live demo evidence](docs/demo/README.md), and [0.1.0 release notes](RELEASE_NOTES.md).

Each confirmation stores the source manifest, concrete input or operation trace, observed output, requirement location, and executable regression. Replay checks the content hash and the repository revision. Generated tests go under the evidence directory, outside the target repository by default.

| Exit | Meaning |
| --- | --- |
| 0 | Completed checks produced bounded results or model proofs without a confirmed violation |
| 1 | At least one independently confirmed violation |
| 2 | Unsupported, inconclusive, or no applicable contracts |
| 3 | Configuration, inference or execution infrastructure failure |

A general audit may report several statuses. Exit code 1 takes precedence if at least one violation is confirmed.

## Security and scope

- The indexer scans bounded text, skips symlinks and common sensitive paths, and parses source without importing target modules. The execution worker compiles only the selected allowlisted standalone function definition.
- Docker replay uses an unprivileged container user with no network or mounted target filesystem, a read-only root, dropped capabilities, and limits on time, processes, CPU, and memory. Local fixture execution is explicitly limited to bundled fixture directories.
- `--sie`, `--ollama`, `propose`, and the live demo send bounded source excerpts or requirements to the chosen endpoints. Local hosting is the default. Path-based exclusions are not content-level secret detection.
- The model supports pure scalar functions, explicitly declared state transitions, and simple `ValueError` behavior. Arbitrary dependencies, side effects, application startup, concurrent actions, and persistent state remain unsupported. Semantic retrieval can surface dependencies for inspection while verification still requires an independently modelable target.
- The local tool was exercised on Apple Silicon with 16 GB of unified memory. CI checks Linux and macOS. Docker uses a 256 MB execution limit per container. Inference model RSS has not been measured.

## Develop

```sh
uv run --no-sync ruff check .
uv run --no-sync mypy falsify
uv run --no-sync pytest -q
FALSIFY_LIVE_SIE=1 FALSIFY_LIVE_OLLAMA=1 FALSIFY_LIVE_DOCKER=1 uv run --no-sync pytest -q
```

Licensed under [MIT](LICENSE).

## Web workspace

![Falsify workspace showing a recorded wallet counterexample](docs/screenshots/workspace.png)

The workspace connects the Falsify engine to a local Next.js interface. Browse the recorded wallet evidence, index a public GitHub snapshot, review a contract, or run approved contracts against bundled fixtures with Docker.

```sh
./scripts/setup-web.sh
FALSIFY_WEB_FIXTURES=1 ./scripts/dev-web.sh
```

Open http://localhost:3000. FastAPI OpenAPI is at http://127.0.0.1:8000/docs. Without the fixture flag, use recorded evidence, import public snapshots, or review contracts without starting a worker. The root .env.example lists local configuration options. Live SIE and Ollama use the same settings as the CLI.

[Web architecture](docs/architecture.md) · [API](docs/api.md) · [Verification](docs/verification.md) · [Security](docs/security.md) · [Deployment](docs/deployment.md)
