# W4 handoff

The CLI runs pre-scan and redaction, read-only classification, policy-gated writes, and report assembly on OpenMinion 0.1.24. Each invocation uses one session and writes classification.json, audit.jsonl, state_after.json, triage_report.json, and run_facts.json. A follow-up validates the previous report before creating an agent, takes its target issue IDs and previous labels, and loads the issue text and initial state from the fixtures.

## Verification

```sh
bash scripts/demo_offline.sh
../../venv-dev/bin/python -m pytest -q
```

The demo took 30.9 seconds. V1 through V4 passed for both the base and follow-up runs. The base write decisions matched fixtures/gold.json. I-107 was denied in both runs. The follow-up denied the area/permissions proposals for I-102, I-103, and I-104.

Pytest reported 39 passed in 63.88 seconds. T5 compared all five artifacts for both runs of the demo across two independent replays, ignoring timestamps, run IDs, previous hashes, and durations. T6 checked the denied writes against store state and run facts. T9 checked both forms of --from and verified that invalid reports reached no Agent.run call.

## Implementation choices and limits

- The demo uses the setup provider label in metadata because OpenMinion represents the custom OpenAI-compatible endpoint internally as the openai adapter.
- The CLI creates a session ID if --session is omitted and skips stage B when there is no proposed action.
- The e2e tests use the e2e marker. Pytest emits one unknown-marker warning because the shared pytest configuration was outside the unit's file scope.
- No fixes to existing source files were needed. Real-provider behavior remains unverified.
