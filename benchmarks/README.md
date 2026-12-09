# Falsify benchmark

The suite contains 21 paired fixtures under `falsify/fixtures/suite`. The 10 development fixtures and 11 held-out fixtures are evaluated separately. In each pair an implementation either meets the stated contract or carries an injected defect. Position A or B alternates across cases. Benchmark labels are stored outside the fixture directories and enter only the metric calculation.

- **Verification** measures fixed symbolic, fixed mixed and adaptive scheduling. The fixed mixed mode has access to the same strategies as adaptive and provides the scheduler ablation. A false negative includes a defective implementation skipped as unsupported. Each confirmation is replayed once more from stored evidence for the reproducibility metric.
- **Retrieval** uses the same prose queries and split-wide code corpora across lexical, lexical with graph context, SIE embedding fusion and SIE reranking. It withholds exact contract bindings. Recall@5 counts the fraction of relevant implementations in the first five results. MRR@6 uses the first relevant implementation in the first six. An embedding-only ordering from the same inference session is the reranker ablation.
- **Local review** optionally asks Qwen to identify violating functions from source and prose, without an oracle, a contract, or target execution. The review baseline receives the natural-language requirement rather than the same reviewed DSL available to the verifier. Its results measure model judgment on the same fixture pairs.
- **Mutation** runs a separate four-mutant smoke benchmark on the bundled wallet. Mutation scores use reviewed contracts and retain the denominator and exclusions.
- **Runtime** uses wall-clock time on the machine that ran the benchmark. Verification uses trusted-local replay only for bundled fixtures. The mutation check uses Docker.

```sh
uv run --no-sync falsify benchmark --sie --ollama --mutation --output .falsify
```

Synthetic fixtures support regression and controlled comparison. They provide no estimate of general performance on production repositories. A retrieval score measures candidate ordering, not defect detection. This graph ablation has limited coverage because most target definitions are intentionally standalone.

The held-out investigation comparison gives each policy two rounds of one target slot per fixture. Each starts with fresh history. Rank-only policies preserve their rankings between rounds. Hybrid uses the first round's evidence to visit less-tested bindings in the second. The comparison measures scheduling under identical slot budgets and uses the same adaptive verifier in every arm. Ground-truth labels score only the resulting confirmations.
