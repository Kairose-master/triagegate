# What We Learned

These observations come from running OpenMinion 0.1.22 and 0.1.24 against a scripted local model server (verified with local mock) and from reading the installed package source. Rows that need a real model say so. Severity is left open until the real-model runs.

## Observations

| # | Observation | Where it surfaced | Suggested change | Severity |
| --- | --- | --- | --- | --- |
| 1 | The `output_type` schema is not sent to the model. It is only used to validate the final text after the run. A model that is not told the format in `instructions` cannot know it. (Verified with local mock: no request contained the schema.) | Typed output; stage A in `agent_factory.py` | State this in the typed-output docs, or add an option to include the JSON schema in the request. | TODO |
| 2 | When `approval_callback` returns `False`, the turn ends. The model is not called again, so it cannot continue with other work in the same run. (Verified with local mock.) | Permissions; led to one `Agent.run` per issue | Document this. An option to return the denial to the model as a tool result and continue the turn would allow multi-item runs. | TODO |
| 3 | A denied write is not visible in `result.stats.tool_errors` (stays 0) or `run_state` (`completed`). Only `metadata["respond_kind"] == "policy_confirmation_prompt"` hints at it. (Verified with local mock.) | Permissions, diagnostics; the audit log written by the callback is our only record | Add a denied-call count or a list of denied calls to `stats`. | TODO |
| 4 | A denied turn's final text is `Confirmation denied. The action was not run.` With `output_type` set, this raises `AgentOutputValidationError`. (Verified with local mock.) | Typed output with write tools; led to separate stages A and B | Skip output validation when the turn ended on a denial, or raise a distinct error type. | TODO |
| 5 | An exception inside `approval_callback` does not run the tool and ends the run with `run_state=failed` and `State machine error: RUNTIME_ERROR: <message>`. The exception is not re-raised to the caller. This is fail-closed. (Verified with local mock.) | Permissions; `gate.py` catches all exceptions and denies | Document the behaviour. Consider exposing the original exception on the result. | TODO |
| 6 | The system prompt includes the working directory path (`Runtime Grounding facts: cwd: ...`). With a hosted provider, that local path is sent off the machine. (Verified with local mock: seen in request bodies.) | Agent execution; `scripts/demo_live.sh` runs from a temporary directory | Document it, and add an option to omit or mask the path. | TODO |
| 7 | A turn with two tool calls made 9 model calls; a turn without tools made about 4–5. Most are internal helper calls (freshness classifier, fact extraction, state machine steps). (Verified with local mock.) Effect on real latency and tokens: not tested yet. | Diagnostics; matters for slow providers such as Portal | Document the helper calls per turn and offer a way to turn off the ones an application does not need. | TODO |
| 8 | `result.text` starts with the agent name prefix `openminion: `. A JSON object still validates through the recovery path; non-object `output_type` values (lists, integers) may fail because of the prefix (not tested). (Verified with local mock.) | Typed output | Keep the raw model text without the prefix in a separate field. | TODO |
| 9 | With `forced_tools=["apply_labels"]` the request still had `tool_choice: "auto"`. How the tool is forced is not visible from the request. Real-model behaviour: not tested yet. | Tools; stage B | Document how `forced_tools` is enforced. | TODO |
| 10 | OpenMinion adds its own user messages that quote the original request mid-text (`CURRENT TASK ...`, `Continue the active task ... Original request: ...`). A replay mock that keys on any message containing the marker loops; OpenMinion then stops with "You have repeated an identical successful tool batch". (Verified with local mock, 0.1.24.) | Offline replay mock | Document the internal request shapes for people building test doubles, or provide a test provider. | TODO |
| 11 | `OPENMINION_HOME` isolates all state; nothing is written to `~/.openminion`. (Verified with local mock.) | Run environment | None. This made per-run isolation simple. | n/a |
| 12 | The changelog uses dated headings without version numbers. Mapping changes to 0.1.22–0.1.24 needed PyPI upload dates. | Version pin decision | Add version numbers to changelog headings. | TODO |
| 13 | Real-model tool selection, schema adherence, `forced_tools` behaviour, and Portal reliability. | Real-model runs | Real-model behaviour is unmeasured. | No real-model run was recorded. |

## Model and provider notes

Not tested yet. See the table in [BUILDING_BLOCKS_TESTED.md](BUILDING_BLOCKS_TESTED.md#model-and-provider-notes).

## Bug reports

None filed. Each report would include the affected version and environment, a minimal reproduction, expected and actual behaviour, impact, and a log excerpt with secrets removed. Security-sensitive findings go to the OpenMinion security policy (https://github.com/openminion/openminion/blob/main/SECURITY.md) or privately to the hackathon team.
