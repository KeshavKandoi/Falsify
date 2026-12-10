# Reproduce the live wallet demonstration

The recorded run used local Superlinked SIE, local Qwen, and independent Python processes in Docker. It audited the reviewed withdrawal contract. The model's proposed draft remained an unapproved artifact.

1. Follow the [installation and local inference setup](../local-setup.md#native-workspace) from a fresh clone.
2. Run the demo. The direct command returns exit 1 after confirming the intentional fault.

   ```sh
   uv run --no-sync falsify demo --output .falsify/live
   ```

3. To automate the expected exit and issue a separate replay from a fresh database, run the following command. Add `--offline` to use Docker with inference disabled.

   ```sh
   ./scripts/reproduce-demo.sh
   ```

The script extracts the case ID from the new run. Case IDs bind to local evidence, including the source root, so the recorded ID is not expected to match a fresh clone.

## Recorded artifacts

| File | Contents |
| --- | --- |
| [Live invocation output](terminal.txt) | Actual Rich stdout with the local path replaced by a repository-relative path |
| [SIE inference](live-inference.json) | Actual model IDs, latencies, shortlist order, and scores |
| [Ollama proposal](contract-proposal.json) | Actual model-generated draft and verbatim source requirement, marked unapproved |
| [Reviewed contract](wallet.contract) | Executable contract used for the faulty withdrawal |
| [Confirmed counterexample](counterexample.json) | Input, expected condition, actual result, and standalone replay result |
| [Generated regression](test_regression.py) | Saved test for the deliberately faulty fixture |

The recorded regression can be checked directly. It must fail at the assertion on the current faulty fixture.

```sh
PYTHONPATH=falsify/fixtures/wallet uv run --no-sync pytest -q docs/demo/test_regression.py
```
