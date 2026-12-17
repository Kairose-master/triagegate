# Building Blocks Tested

OpenMinion versions: 0.1.22 and 0.1.24 (pinned: 0.1.24). Python 3.13.

Status labels:

- **Verified with local mock**: the real OpenMinion runtime ran against a scripted OpenAI-compatible server on `127.0.0.1`. Tool registration, policy decisions, callback calls, and output validation took the real code paths. The model's choices were scripted.
- **Verified from source**: read in the installed package source.
- **Not tested yet**: needs a real model or was not attempted.

Unless noted, every mock result below was identical on 0.1.22 and 0.1.24.

## Summary

| Block | What we tried | Result | Friction / feedback | Evidence |
| --- | --- | --- | --- | --- |
| Agent execution (`Agent`, `run`) | `Agent(...)` with tools and `output_type`; several `run` calls sharing one `session_id` | Verified with local mock. `run` returns `output`, `text`, `run_state`, `stats`, `metadata`. A mock turn with two tool calls made `stats.llm_calls=9`; a turn with no tool call made about 4–5. | `result.text` starts with the agent name prefix `openminion: `. Internal helper calls (freshness classifier, fact extraction, state machine steps) multiply model calls per turn. | Spike scenario A; W5 mock smoke (`tests/mock/smoke_mock.py`) |
| Models / providers: `custom-openai-compatible` | `openminion setup --provider custom-openai-compatible --base-url http://127.0.0.1:<port>/v1 --model mock-model --no-chat` with `OPENAI_COMPATIBLE_API_KEY` set to a dummy value | Verified with local mock. This is the offline replay path. OpenMinion sent only non-streaming requests. | None | `tests/mock/README.md`, `scripts/demo_offline.sh` |
| Models / providers: `cortensor-portal` | `openminion setup --provider cortensor-portal --model oss-20b --no-chat` with a dummy key | Setup saved the configuration without a network call. Setup output says Portal support is experimental, can be slow or unstable, and does not retry automatically. Real calls: not tested yet. | Real Portal calls are unmeasured. | Spike §1 |
| Models / providers: other real provider | n/a | Not tested yet | Real-provider behaviour is unmeasured. | No doctor output or request ID was recorded. |
| Tools: risk declarations | `@tool(min_scope="READ_ONLY", idempotent=True)` for read tools, plain `@tool` for `apply_labels`, `@tool(dangerous=True)` for `close_issue` | Verified with local mock. Read tools run without calling the approval callback. Plain `@tool` and `dangerous=True` both call it. | None | Spike scenarios A, D, E |
| Tools: closures | `@tool` declared inside a factory function that closes over a store | Verified with local mock (0.1.24). The callback is called and the tool body runs. | None | Spike `closure_check.py` |
| Tools: `forced_tools` | `forced_tools=["apply_labels"]` | The request to the mock still had `tool_choice: "auto"`. Whether a real model is forced to call the tool: not tested yet. | The enforcement mechanism is not visible in the request. | Spike §4 item 6 |
| Permissions: `approval_callback` | Callback returning `True`, returning `False`, and raising | Verified with local mock. Arguments are `(tool_name, args, approval_id)`; `approval_id` was never empty. `True` allows that one call. `False`: the tool body does not run and the turn ends with `Confirmation denied. The action was not run.` Raising: the tool does not run and the run ends with `run_state=failed`. | A denial ends the turn; the model is not called again. A denial is not visible in `stats.tool_errors` (0) or `run_state` (`completed`); `metadata["respond_kind"]` is `policy_confirmation_prompt`. | Spike scenarios A, B, D, E, I, K; W5 mock smoke (I-101 allowed, I-105 denied) |
| Permissions: no callback, `thread_id` resume | Write tool without a callback, then `run("yes", thread_id=...)` | Without a callback the turn stops with `Policy confirmation required. apply_labels Risk: write ...`. After the resume the write tool ran, but the resumed run's text was `State machine error: LLM did not return structured output`, likely because the mock could not answer an internal structured request. Behaviour with a real model: not tested yet. | Real-model resume behaviour is unmeasured. | Spike scenarios C, J |
| Typed output (`output_type`, validation errors) | `output_type=<Pydantic model>` together with tools; final text as clean JSON, JSON with prose around it, and non-JSON | Verified with local mock. Tools and `output_type` work in the same run. Clean JSON and JSON with surrounding prose validate. Non-JSON raises `AgentOutputValidationError` with `raw_text` and `validation_error`. | The `output_type` schema is never sent to the model; it is only applied to the final text afterwards. The schema must be written into `instructions`. A denied write in the same run causes `AgentOutputValidationError`. How often a real model follows the schema: not tested yet. | Spike scenarios A, F, G; source `api/agent.py::_coerce_output` |
| Sessions (`session_id`) | Eight `Agent.run` calls (stage A and B for two issues, twice) in one session | Verified with local mock. The second pass in the same session produced the same trace as the first. Whether a real model keeps the follow-up rule across runs: not tested yet. | Whether a real model keeps a follow-up rule across runs is unmeasured. | W5 mock smoke |
| State isolation (`OPENMINION_HOME`) | `OPENMINION_HOME` set to a temporary directory | Verified with local mock. `setup` and `Agent` write only under `$OPENMINION_HOME/.openminion/`; no `~/.openminion` was created. | None | Spike §4 item 3 |
| Memory (default provider, automatic fact extraction) | n/a | Not tested yet. Fact extraction requests (`submit_output`) were observed in mock traffic. | Real-model memory behaviour is unmeasured. | No real-model memory evidence was recorded. |
| Delegation (`subagent`) | n/a | Not tested yet | Delegation behaviour is unmeasured. | No evidence was recorded. |
| Errors: `ProviderError`, `TurnTimeoutError`, `timeout_seconds` | n/a | Not tested yet. Both are exported from the `openminion` root in 0.1.22 and 0.1.24. | Real-model error behaviour is unmeasured. | Spike §1 (exports) |
| Diagnostics: result `stats`, `run_id`, `metadata` | Read after each run | Verified with local mock. `stats.llm_calls` and `stats.tool_calls` are populated. | `stats` does not count denied tool calls. | Spike §3; offline replay |
| Diagnostics: `openminion doctor --check-turn`, `openminion status tokens` | n/a | Not tested yet | Doctor and token-status output are unmeasured. | No doctor or token-status output was recorded. |
| Version comparison 0.1.22 vs 0.1.24 | Same 12 mock scenarios on both; compared signatures, root exports, `pip freeze`, package source | Public signatures of `Agent`, `Agent.run`, `tool`, `subagent` and the root exports are identical. All 12 scenarios gave the same results. 0.1.24 adds `pillow` and fixes `AgentOutputValidationError.validation_error` to hold the error from the JSON recovery retry. Real-model difference: not tested yet. | The changelog uses dated headings without version numbers, so mapping entries to releases takes PyPI upload dates. | Spike §1 |
| Not tested (cut from scope) | Handoff, tasks/cron, skills, MCP, HTTP API, Gemma4 | n/a | n/a | n/a |

## Model and provider notes

| Provider / model | Tool-call behavior | Latency (from logs) | Reliability notes | Evidence |
| --- | --- | --- | --- | --- |
| Local mock (`custom-openai-compatible`, `mock-model`) | Scripted; not a model | Stage A 0.8–1.2 s, stage B 0.5–0.7 s per run (mock, local) | Deterministic | tests/mock/smoke_mock.py |
| `cortensor-portal` / `oss-20b` | Unmeasured | Unmeasured | Unmeasured | No real-model run was recorded |
| Other provider | Unmeasured | Unmeasured | Unmeasured | No real-model run was recorded |
