# Falsify 0.1.0

Falsify verifies reviewed behavioral contracts against a restricted Python model. It searches for counterexamples using Z3, boundary analysis, and Hypothesis, independently confirms violations in Docker, and saves reproducible evidence.

- The wallet now specifies the exact successful debit alongside invalid-withdrawal preservation.
- Mutation reports include per-requirement coverage, observable differences, unapproved candidate invariants, and explicit equivalence outcomes.
- Hybrid investigation combines lexical and semantic ranking with explicit bindings, code structure, coverage, and prior verification results. Bounded exploration can visit targets deferred by earlier runs.
- The [recorded demo](docs/demo/README.md) includes local SIE reranking, an Ollama draft, reviewed evidence, and fresh-clone reproduction instructions.
- The [benchmark](benchmarks/live-results.json) includes equal-budget held-out scheduling trials and a measured wallet mutation run.

Verification covers standalone functions, bounded scalar state transitions, and documented exception behavior. Unresolved model or execution limitations remain explicit in the audit. Integration tests for live services run only when those services are enabled.

## Local workspace

Clone the repository and run ./scripts/install.sh followed by ./scripts/start.sh. The release includes the Next.js workspace, FastAPI, SQLite, and the existing CLI. Compose serves recorded evidence locally. Run the native workspace for contract review, local inference, and opt-in Docker fixture verification. Install the CLI from Git or use a wheel built from the release source.
