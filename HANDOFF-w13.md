# W13 handoff

- W1 adds JSON issue loading, an in-memory issue store with sorted state and write history, and five OpenMinion tools. Similarity uses lowercase word sets and ranks by the full Jaccard score before rounding the returned score to two decimal places.
- `fixtures/gold.json` records all eight base-run expectations for reference.
- W3 adds V1 through V4 and a verifier entry point with `--issues` support. The verifier hashes the previous raw audit line without its newline, matching W2.
- The golden fixtures contain one passing base run and five tampered runs. The generator rebuilds the hash chains independently. The denied-close sample fails both V2 and V3 because the state change has no allow record and matches a deny record.

## Tests

```sh
/workspace/hackathon/cortensor-hackathon-5/venv-dev/bin/python -m pytest -q tests/test_verify.py
```

8 passed in 0.40s. Coverage includes all six golden samples, the expected-issues override, and the tool factory and write bodies.

## Deviations and open questions

No contract deviations or open questions for W13. `verify_dir` accepts an optional keyword-only `issues_path` to share the CLI override with Python callers. Top-level CLI integration belongs to the later runner unit.
