# Verification in the workspace

1. Connect a bundled fixture or index a public GitHub repository.
2. Review an existing contract or ask Ollama to propose a draft for a bundled fixture.
3. Validate and approve the exact contract version. Editing creates an unapproved draft.
4. Run the local fixture audit and watch events from repository indexing, contract compilation, verification, and confirmed replay.
5. Open Counterexample Lab to inspect the witness, replay it, or download a regression. Export JSON or SARIF from Verification.

The analyzer supports standalone, allowlisted Python functions, scalar state transitions, and explicit exception contracts. Budgets bound verification and replay. A symbolic proof is only within the supported model. Bounded tests report that no counterexample was found, and unsupported and inconclusive results remain visible. See the [recorded demo](demo/README.md) for a reproducible CLI walkthrough.
