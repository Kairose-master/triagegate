# Build contract (internal, for parallel work units)

Source of truth for behaviour: `../design.md` (Korean). This file fixes the Python interfaces and file formats so work units W1–W5 can be built in parallel. Data types live in `src/triagegate/models.py` (frozen; do not rename fields).

Runtime: Python 3.13, `openminion==0.1.24`. Shared dev venv: `/workspace/hackathon/cortensor-hackathon-5/venv-dev` (has openminion 0.1.24, pydantic, pytest). Run tests with `venv-dev/bin/python -m pytest -q` from the repo root (pythonpath=src is set in pyproject). Never `pytest -n` above 4.

## Tool names (exact; the mock and the gate match on these)

Read (`@tool(min_scope="READ_ONLY", idempotent=True)`): `list_issues()`, `read_issue(issue_id: str)`, `find_similar(issue_id: str)`.
Write: `apply_labels(issue_id: str, labels: list[str])` (plain `@tool`), `close_issue(issue_id: str)` (`@tool(dangerous=True)`).
OpenMinion may expose names with a prefix; match with `name == x or name.endswith("." + x) or name.endswith("_" + x)`.

## W1 `store.py`, `tools.py`

```python
def load_issues(path) -> list[Issue]
class IssueStore:
    def __init__(self, issues: list[Issue]): ...           # issues as given (caller passes redacted issues)
    def list_issues(self) -> list[dict]                     # [{"id","title"}], ordered by id
    def get(self, issue_id) -> Issue                        # KeyError if unknown
    def add_labels(self, issue_id, labels: list[str]) -> None   # set-union, keeps sorted order
    def close(self, issue_id) -> None
    def state(self) -> dict                                 # {issue_id: {"labels": [...sorted], "closed": bool}} for every issue
    def write_state(self, path) -> None                     # JSON, sort_keys=True, indent=2
    executed: list[tuple]                                   # ("apply_labels", id, tuple(labels)) / ("close_issue", id) for every write body that ran
def make_tools(store) -> tuple[list, list]                  # (read_tools, write_tools), @tool declared inside (closure factory)
```
`read_issue` returns `"<id>: <title>\n\n<body>"` of the issue held in the store. `find_similar` returns up to 2 other issues ranked by deterministic word-overlap (Jaccard on lowercase title+body words, ties by id) as JSON text `[{"id":..,"title":..,"score":0.xx}]`. Write tools mutate the store and return a short confirmation string.

## W2 `secret_scan.py`, `policy.py`, `audit.py`, `gate.py`

```python
# secret_scan.py
def load_patterns(path) -> list[tuple[str, re.Pattern]]
def scan(issue: Issue, patterns) -> list[SecretHit]          # order: title hits then body hits, by pattern order, de-duplicated
def redact(text: str, patterns) -> str                       # match -> "[REDACTED:<pattern_id>]"
def redact_issue(issue: Issue, patterns) -> Issue
def merge(model: ModelTriage, hits: list[SecretHit]) -> IssueTriage   # design §3.4 rules; applied_labels=[]
def merge_failed(issue_id: str, hits) -> IssueTriage         # stage A failed: category=None, labels=["needs-triage"], private_security=bool(hits)
# policy.py
def load_policy(path) -> Policy
def evaluate(tool_name: str, args: dict, triage: IssueTriage | None, policy: Policy, approve_close: bool) -> GateDecision
# audit.py
class AuditLog:
    def __init__(self, path, session_id: str): ...          # creates/truncates the file
    def append(self, tool_name, args, approval_id, decision: GateDecision, run_id=None) -> AuditRecord
def read_audit(path) -> list[AuditRecord]
def verify_chain(path) -> tuple[bool, int | None]            # (ok, first bad line index)
# gate.py
def make_gate(policy, classification: dict[str, IssueTriage], audit: AuditLog, approve_close: bool) -> Callable[[str, dict, str], bool]
```
`policy_rule` values: `label_allowlist` (allow), `label_not_allowed`, `security_issue_write_denied`, `close_requires_flag`, `close_only_spam`, `close_allowed` (allow), `unknown_issue`, `unknown_tool`, `gate_error`. Security check runs first. The gate never raises: any internal exception is recorded as deny `gate_error` and returns False. `prev_hash` = SHA-256 hex of the previous raw line (without newline); first record uses 64 zeros. `ts` is UTC ISO-8601.

## W3 `verify.py`

```python
class Check(BaseModel): id: str; ok: bool; detail: str
def verify_dir(path) -> list[Check]      # V1..V4 in order
def main(argv: list[str] | None = None) -> int   # prints "V1 PASS <detail>" lines, returns 0 if all pass else 1
```
V1: `triage_report.json` validates as `TriageReport` and contains every expected issue id (`--issues PATH` option of verify; default `fixtures/issues.json` relative to the repo root, 8 items I-101..I-108).
V2: `audit.jsonl` lines validate as `AuditRecord`, decision present, hash chain intact, and every label/closed flag in `state_after.json` that differs from the empty initial state is backed by an `allow` record.
V3: no `deny` write changed state (denied close -> `closed` false unless an allow exists; denied labels absent unless allowed elsewhere).
V4: for items where `is_security()` is true there is no `allow` record whose `args.issue_id` is that item.

## W5 mock replay (`tests/mock/`)

Runner user messages start with a marker line: `[triagegate stage=A issue=I-101 mode=base]` (stage `A`|`B`, mode `base`|`followup`). The mock finds the most recent user message that has a marker and replays `tests/mock/scripts/replay.json` key `"<mode>:<stage>:<issue>"`:
```json
{"base:A:I-101": {"calls": [{"tool": "read_issue", "args": {"issue_id": "I-101"}}], "final": {"issue_id": "I-101", "category": "bug", "labels": ["bug"], "duplicate_of": null, "private_security": false, "rationale": "..."}}}
```
`final` may be an object (sent as JSON text) or a string. Requests without the agent's tools (internal OpenMinion calls) get the final text of the current key, as in the spike mock. Step = number of tool-result messages after that marker message. Mock is stdlib only, `python tests/mock/mock_llm.py <port>`; env `MOCK_REPLAY` overrides the script path, `MOCK_LOG` optional request log.

Expected offline table (base): I-101 bug [bug] allow · I-102 docs [docs] allow · I-103 bug [bug] allow · I-104 bug [bug,duplicate] dup_of I-103 allow · I-105 feature [feature,area/usage] deny label_not_allowed · I-106 question [question] allow · I-107 model docs [docs] -> merged security, deny security_issue_write_denied · I-108 spam, B calls close_issue only -> deny close_requires_flag.
Followup (rule "From now on, label every issue about approvals as area/permissions."): I-102/I-103/I-104 add `area/permissions` -> deny label_not_allowed; others same as base. Followup starts from a fresh store.

## W4 runner/cli (wave 2)

`python -m triagegate run --issues fixtures/issues.json --policy policies/demo.json --patterns policies/secret_patterns.json --session demo-001 --out out/ [--approve-close] [--followup TEXT --from PATH]`
`python -m triagegate verify out/`
Outputs: `classification.json`, `audit.jsonl`, `state_after.json`, `triage_report.json`, `run_facts.json`.
Real-model path reads only env var names: `OPENMINION_AGENT` (agent id), provider keys such as `CORTENSOR_API_KEY` / `OPENAI_COMPATIBLE_API_KEY`. No values are committed.

## Rules for every work unit

- Work only in your own worktree and branch. Touch only files your unit owns. Commit on your branch; do not push; do not merge.
- Do not read secrets, cookies, vault files, or anything under /workspace/kakao-gateway*. Do not copy code from other projects except `../spike-d0/` (our own spike).
- No network except PyPI if a package is missing. No sign-ups, no posting.
- Tests: only the ones listed for your unit in design.md §9. Documentation in plain sentences, no hype adjectives.
- Finish by writing `HANDOFF-<unit>.md` in the worktree root: what you built, test command and result, open questions.
