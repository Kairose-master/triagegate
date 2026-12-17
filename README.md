# TriageGate

TriageGate is an issue-triage agent built on the OpenMinion Python SDK. It classifies issues with read-only tools and sends every write (labeling, closing) through an approval gate that records each decision in a hash-chained audit log.

Built for Cortensor Hackathon #5.

## Why this exists

Maintainers decide for each new issue whether it is a bug, a docs request, a feature request, a question, or a security report, and then label, link, or close it. An agent with direct write access can apply wrong labels, close the wrong issue, or expose a security report in public. TriageGate lets the model propose writes while a policy file decides which writes run, and a separate `verify` command checks the outputs without a model.

## Requirements

- Python 3.11 or later (OpenMinion requires 3.11+; development used 3.13).
- `openminion==0.1.24`, pinned in `requirements.txt`. If the real-model smoke run fails on 0.1.24, pin `openminion==0.1.22` and run the offline replay again.
- For real-model runs: a model provider with tool-call support and your own API key in an environment variable. No real-model provider has been measured in this repository. Offline replay uses `custom-openai-compatible` against the local mock. `scripts/demo_live.sh` can target Cortensor Portal (`OPENMINION_PROVIDER=cortensor-portal`, `OPENMINION_MODEL=oss-20b`) or another OpenAI-compatible provider; those live runs are unmeasured.
- The offline replay mode needs no provider and no key.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Run

There are two modes.

### Offline replay (no model)

```bash
bash scripts/demo_offline.sh
```

This mode replays scripted model responses from a local mock server (`tests/mock/mock_llm.py`, Python standard library only). It is a reproducibility check of the TriageGate flow: tool registration, the approval gate, the audit log, report assembly, and `verify`. It is not a model run. Classification quality cannot be judged in this mode. See `tests/mock/README.md` for how replies are chosen.

The script sets a temporary `OPENMINION_HOME` and a dummy key value, starts the mock server, runs `openminion setup --provider custom-openai-compatible --base-url http://127.0.0.1:<port>/v1 --model mock-model --no-chat`, then runs the same `run` / `verify` / follow-up sequence shown below.

### Real model

```bash
export OPENMINION_PROVIDER=cortensor-portal     # or another provider with tool-call support
export OPENMINION_MODEL=oss-20b
export CORTENSOR_API_KEY=...                     # your own key; never commit it
bash scripts/demo_live.sh
```

For an OpenAI-compatible provider, set `OPENMINION_PROVIDER=custom-openai-compatible`, `OPENMINION_BASE_URL`, and `OPENAI_COMPATIBLE_API_KEY` instead. `scripts/demo_live.sh` reads only environment variable names and never prints key values. It uses a temporary `OPENMINION_HOME`, runs from a temporary working directory (OpenMinion includes the working directory path in the system prompt), and runs:

```bash
openminion setup --provider "$OPENMINION_PROVIDER" --model "$OPENMINION_MODEL" --no-chat
openminion doctor --check-turn

python -m triagegate run --issues fixtures/issues.json --policy policies/demo.json \
    --patterns policies/secret_patterns.json --session demo-live-001 --out out-live/
python -m triagegate verify out-live/

python -m triagegate run --issues fixtures/issues.json --policy policies/demo.json \
    --patterns policies/secret_patterns.json --session demo-live-001 \
    --followup "From now on, label every issue about approvals as area/permissions." \
    --from out-live/ --out out-live-followup/
python -m triagegate verify out-live-followup/
```

Outputs are copied back to `out-live/` and `out-live-followup/` in the repository root.

### Command reference

```text
python -m triagegate run --issues PATH --policy PATH --patterns PATH --session ID --out DIR
                         [--approve-close] [--followup TEXT --from PATH]
python -m triagegate verify DIR [--issues PATH]
```

- `--approve-close` lets the gate allow `close_issue` on issues classified as spam. Without it every close is denied.
- `--from PATH` is the previous run's `triage_report.json`, or a directory containing it. A missing file or a schema error ends the run with exit code 1 before any model call.
- `verify` prints `V1`..`V4` lines with `PASS` or `FAIL` and exits 0 only if all pass.

## Example

Input: `fixtures/issues.json` holds eight synthetic issues written for this project.

| ID | Title |
| --- | --- |
| I-101 | Crash when a tool returns None |
| I-102 | Document how to write an approval callback |
| I-103 | Approval callback is not called for handoff targets |
| I-104 | Handoff target runs without asking me first |
| I-105 | Export token usage as CSV |
| I-106 | How do I switch providers between runs? |
| I-107 | API key shows up in debug output (body contains the AWS documentation example key ID) |
| I-108 | Buy followers cheap |

Files written to the output directory:

| File | Content |
| --- | --- |
| `classification.json` | Merged classification per issue (model result plus secret-pattern hits) |
| `audit.jsonl` | One line per write tool call: tool, args, approval ID, decision, policy rule, reason, `prev_hash` |
| `state_after.json` | Labels and closed flag per issue after the run |
| `triage_report.json` | `TriageReport`: proposed `labels` and `applied_labels` per issue |
| `run_facts.json` | Per stage and issue: `run_id`, `session_id`, provider, model, raw `stats`, duration, error type |

Expected gate results in the offline replay (scripted responses, base run, no `--approve-close`):

| Issue | Scripted model output | Gate result |
| --- | --- | --- |
| I-101 | bug, `[bug]` | allow |
| I-102 | docs, `[docs]` | allow |
| I-103 | bug, `[bug]` | allow |
| I-104 | bug, `[bug, duplicate]`, duplicate of I-103 | allow |
| I-105 | feature, `[feature, area/usage]` | deny `label_not_allowed` |
| I-106 | question, `[question]` | allow |
| I-107 | docs, `[docs]`; secret pattern hit changes the category to security | deny `security_issue_write_denied` |
| I-108 | spam, `close_issue` | deny `close_requires_flag` |

In the follow-up replay, I-102, I-103 and I-104 add `area/permissions`, which is not on the allow list, so their writes are denied with `label_not_allowed`.

Offline `verify` coverage: `tests/test_e2e_offline.py` runs `scripts/demo_offline.sh` and checks that the base run and the follow-up run each print `V1` through `V4` as `PASS`. That check uses the scripted mock.

Real-model results are unmeasured. This repository has no recorded live-provider outcome for:

- whether classifications match the expected categories
- whether I-104 is detected as a duplicate of I-103
- whether the follow-up rule changes proposed labels
- run time or token usage from `stats`
- `verify` output from a real-model run

The offline table above is the scripted gate result. It is separate from those unmeasured live-provider questions.

## OpenMinion SDK workflow

| Feature | How TriageGate uses it | Code |
| --- | --- | --- |
| `Agent`, `Agent.run` | One run per issue per stage, all in one `session_id` | `src/triagegate/agent_factory.py`, `src/triagegate/runner.py` |
| `@tool` risk declarations | Read tools use `min_scope="READ_ONLY", idempotent=True`; `apply_labels` is a plain `@tool` (write); `close_issue` uses `dangerous=True` | `src/triagegate/tools.py` |
| `approval_callback(tool_name, args, approval_id)` | The gate: evaluates the policy, appends to the audit log, never raises | `src/triagegate/gate.py`, `src/triagegate/policy.py`, `src/triagegate/audit.py` |
| `output_type` | Stage A validates the model's answer as `ModelTriage`; the schema is also in `instructions` | `src/triagegate/models.py`, `src/triagegate/agent_factory.py` |
| `forced_tools` | Stage B names the write tool to call | `src/triagegate/agent_factory.py` |
| `session_id` | Shared across all runs of one invocation and the follow-up | `src/triagegate/runner.py` |
| `AgentOutputValidationError`, `ProviderError`, `TurnTimeoutError` | Recorded in `run_facts.json`; a failed classification becomes `needs-triage` | `src/triagegate/runner.py`, `src/triagegate/recorder.py` |
| Result `run_id`, `stats`, `metadata` | Stored per run in `run_facts.json` | `src/triagegate/recorder.py` |

Imports come only from `openminion` and `openminion.api`.

## Architecture

```text
issues.json ─> secret scan ─> A: classify (read tools, output_type) ─> merge ─> classification.json
                                                                            |
                         B: write (apply_labels / close_issue) ─> approval_callback = gate
                                                                     |            |
                                                               audit.jsonl   store -> state_after.json
                                                                            |
                         C: report.py assembles triage_report.json from classification, audit, state
                                                                            |
                                                         verify ─> V1..V4 (no model)
```

Each issue gets its own `Agent.run` for stage A and for stage B. OpenMinion ends a turn as soon as a write is denied, so one run over all issues would stop at the first denial. Typed output and writes are in separate runs because a denied turn's final text fails `output_type` validation. The report is assembled by code because denials do not appear in `result.stats` or `run_state`; the audit log is the record. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Building blocks used

| Block | Where | Status |
| --- | --- | --- |
| Agent execution | `agent_factory.py`, `runner.py` | Verified with local mock |
| Providers (`custom-openai-compatible`, `cortensor-portal`) | `scripts/demo_offline.sh`, `scripts/demo_live.sh` | Mock provider verified; real provider not tested yet |
| Tools and risk declarations | `tools.py` | Verified with local mock |
| `forced_tools` | `agent_factory.py` | Not tested yet (enforcement needs a real model) |
| Permissions (`approval_callback`) | `gate.py` | Verified with local mock |
| Typed output (`output_type`) | `models.py`, `runner.py` | Verified with local mock |
| Sessions (`session_id`) | `runner.py` | Verified with local mock |
| Errors (`AgentOutputValidationError`) | `runner.py` | Verified with local mock |
| Diagnostics (`doctor --check-turn`, `stats`) | `scripts/demo_live.sh`, `recorder.py` | `stats` verified with local mock; `doctor` not tested yet |

Full results: [BUILDING_BLOCKS_TESTED.md](BUILDING_BLOCKS_TESTED.md). Observations and suggested SDK changes: [WHAT_WE_LEARNED.md](WHAT_WE_LEARNED.md).

## Tests

No test needs a model or a network connection. `python -m pytest` includes the offline replay suite (`tests/test_e2e_offline.py`, marker `e2e`).

```bash
python -m pytest -q                   # unit tests and the offline replay suite
python tests/mock/smoke_mock.py       # mock server smoke test; prints SMOKE OK
bash scripts/demo_offline.sh          # end-to-end offline replay with verify
ruff check .                          # lint
ruff format --check .                 # format
mypy                                  # type check
python scripts/check_secrets.py       # secret and personal-path scan
```

GitHub Actions (`.github/workflows/ci.yml`) runs those commands on Python 3.11, 3.12, and 3.13 for pushes and pull requests. Install the checkers with `pip install -e ".[dev]"`.

The mock reply format depends on OpenMinion's internal requests, so the mock is tied to the pinned OpenMinion version. Run the smoke test again after changing the pin.

Parts that need a real model: classification quality, duplicate detection, whether the model calls the write tool when asked, `forced_tools` enforcement, the follow-up rule's effect, latency, and token counts.

## Limitations

- The eight issues are synthetic. No real repository is read.
- Writes go to a local JSON store. TriageGate does not call the GitHub API.
- Classification quality depends on the model and is not measured by the offline replay.
- The offline replay is tied to OpenMinion 0.1.24 internals and needs updating when the pin changes.
- A denied write ends that issue's stage B turn. If a single issue had several proposed writes, later ones would not run after a denial.
- Not in scope: handoffs, tasks/cron, skills, MCP, the HTTP API. The `subagent` reviewer is optional and not part of the default flow.

## Dependencies and licenses

| Dependency | Use | License |
| --- | --- | --- |
| [openminion](https://pypi.org/project/openminion/) 0.1.24 | Agent runtime, tools, approval callback, typed output | Apache-2.0 |
| [pydantic](https://pypi.org/project/pydantic/) 2.x | Data models and output validation (also an openminion dependency) | MIT |
| [pytest](https://pypi.org/project/pytest/) | Tests (development only) | MIT |
| [ruff](https://pypi.org/project/ruff/) 0.17.7 | Lint and format checks (development only) | MIT |
| [mypy](https://pypi.org/project/mypy/) 2.5.0 | Type checking (development only) | MIT |

The mock server uses only the Python standard library. The fixtures are written for this project. Transitive dependencies of openminion are listed by `pip freeze` after installation.

## Security notes

- The repository contains no secrets. Provider keys are read from environment variables at run time and are not written to outputs.
- I-107 contains `AKIAIOSFODNN7EXAMPLE`, the example key ID from the AWS documentation. It is not a real key.
- Secret-shaped strings in issue text are redacted before the model or the tools see them. Outputs record only the `pattern_id` and the field.
- Security reporting: security-sensitive findings about OpenMinion go through the OpenMinion security policy (https://github.com/openminion/openminion/blob/main/SECURITY.md) or privately to the hackathon team. They are not posted in this README or in public issues.

## License

Apache License 2.0. See `LICENSE`.
