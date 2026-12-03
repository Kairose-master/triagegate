# HANDOFF W5a: offline replay mock

## Built

- `tests/mock/mock_llm.py`: stdlib OpenAI-compatible server (`python tests/mock/mock_llm.py <port>`).
  Replays `"<mode>:<stage>:<issue>"` keys from the newest user message that starts with the marker
  line; step = `role:"tool"` messages after that message. Helper requests without the TriageGate tools
  get the key's `final` text. Streaming (SSE) and non-streaming replies. Deterministic tool call ids.
  Env: `MOCK_REPLAY`, `MOCK_LOG`, and `MOCK_LOG_BODY=1` (debug: full request bodies in the log).
- `tests/mock/scripts/replay.json`: 32 keys per the INTERFACES expected table (A: read_issue,
  find_similar, ModelTriage; B: one write then `done`; I-108 close_issue; I-107 model says docs;
  I-104 duplicate_of I-103; followup adds `area/permissions` to I-102/I-103/I-104).
- `tests/mock/smoke_mock.py`: standalone check (imports only `triagegate.models`).
- `tests/mock/README.md`: usage, selection rules, script table, the "not a model run" statement.

## Test

```
/workspace/hackathon/cortensor-hackathon-5/venv-dev/bin/python tests/mock/smoke_mock.py
```
Result: `SMOKE OK`, exit 0. Ran it twice from separate processes; output was identical apart from
timings. It checks: replay.json shape (32 keys); raw HTTP non-stream and stream replies; for one
shared session, stage A I-101 and I-105 with `output_type=ModelTriage` parse to the scripted triage;
stage B callback sees `apply_labels` with the scripted args and a non-empty approval_id; approved for
I-101 (body ran), denied for I-105 (body did not run); a second pass in the same session gives the
same trace; no request hit an unknown key or a missing tool.

Timings (one run): `openminion setup` 2.7 s; stage A 0.8–1.2 s; stage B 0.5–0.7 s; two passes
(8 Agent.run calls) 7.6 s; 64 mock requests in total.

## Deviations from the contract

- Step anchoring uses only user messages that *start* with the marker (INTERFACES says "has a
  marker"). Reason: OpenMinion 0.1.24 adds its own user messages that quote the original request
  mid-text ("CURRENT TASK ...", "Continue the active task ... Original request: [triagegate ...]").
  With "has a marker" the step reset to 0 after each tool result, the same tool was called again,
  and OpenMinion stopped with "You have repeated an identical successful tool batch". The runner
  must therefore put the marker at the very start of the user message (as INTERFACES already says).
- If no message starts with a marker, the key comes from a marker anywhere in the request, then from
  the last key the server saw (helper requests such as the freshness classifier quote the text).

## Notes for W4 (observed with 0.1.24 against this mock)

- `r.text` is prefixed with `openminion: ` (e.g. `openminion: done`).
- A denied write ends the stage B turn: text `openminion: Confirmation denied. The action was not
  run.`, 4 LLM calls. Stage B should run without `output_type` (spike: denial + output_type gives
  AgentOutputValidationError).
- llm_calls per run: stage A 9, stage B allowed 8. OpenMinion sent only non-streaming requests;
  streaming was checked with a direct HTTP request.

## Open questions

- None blocking. If W4 changes the marker format or tool names, update `MARKER` / `AGENT_TOOLS` in
  `mock_llm.py`.
