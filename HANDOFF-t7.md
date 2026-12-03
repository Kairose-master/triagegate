# HANDOFF T7: repository secret and personal-path scan

## Built

- `scripts/check_secrets.py` (stdlib only). Lists files with `git ls-files -z`, reads the working tree (symlink targets are scanned as text; the link is not followed), and prints each hit as `file:line:pattern_id`. Exit 1 when any hit remains, 0 when clean, 2 on usage or scan errors.
- Patterns: the four entries in `policies/secret_patterns.json`, plus `openai_api_key` (`sk-[A-Za-z0-9]{20,}`), `slack_token` (`xox[baprs]-`), and `google_api_key` (`AIza[0-9A-Za-z_-]{35}`). Personal directory prefixes use ids `personal_home`, `personal_users`, and `personal_workspace`.
- Allowlist: the AWS documentation example key `AKIAIOSFODNN7EXAMPLE`, lines in `policies/secret_patterns.json` that contain a `"regex"` field, and the dummy value `mock-not-a-real-key` when it is the matched text. `PATH_ALLOWLIST` is empty, so personal paths are always reported.
- If `gitleaks` is on `PATH`, the script prints `gitleaks: found on PATH; not used` to stderr and does not run it. Design §9 says to use gitleaks when it is installed. This unit follows the task brief: detect the binary, do not depend on it.
- `tests/test_secrets_scan_repo.py`: fixture repos cover the policy patterns, the generic patterns, the three personal prefixes, the allowlists, an untracked file being ignored, a missing patterns file, and a fake `gitleaks` that exits 3 if executed. The full-repo test calls `pytest.xfail` with the hit list when every hit is outside the files this unit added.

## Hits left in other units' files

The repo scan reports these hits. They are not in T7's files, so they were not edited:

- `docs/INTERFACES.md:5:personal_workspace`
- `docs/INTERFACES.md:87:personal_workspace`
- `HANDOFF-w2.md:8:personal_workspace`
- `HANDOFF-w5.md:19:personal_workspace`

`test_repo_has_no_secret_or_personal_path_hits` xfails with that list in the reason. A hit in `scripts/check_secrets.py`, `tests/test_secrets_scan_repo.py`, or this handoff fails the test instead.

## Test

From the repo root, with the shared dev venv (its absolute path is a personal path, so it is not written here):

```sh
PYTHONDONTWRITEBYTECODE=1 ../../venv-dev/bin/python -m pytest -q -p no:cacheprovider -rx tests/test_secrets_scan_repo.py
```

Result: `5 passed, 1 xfailed`. The xfail reason is the four hits above. `gitleaks` is installed in this environment; the script noted it and did not execute it (covered by `test_gitleaks_on_path_is_not_executed`).

## Open questions

1. The four personal-path hits belong to the owners of `docs/INTERFACES.md`, `HANDOFF-w2.md`, and `HANDOFF-w5.md`. After those lines no longer contain a personal directory prefix, the repo test passes without xfail.
2. No path exception was added. If a tracked file must name one of those prefixes, the owner can add that relative path or the exact line text to `PATH_ALLOWLIST` in `scripts/check_secrets.py`.
