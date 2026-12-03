# HANDOFF W6: documentation draft

## Built

- `README.md`: proposal §7 outline (the README skeleton; the unit brief calls it §5). States that the offline replay (`bash scripts/demo_offline.sh`) replays scripted responses from a local mock server and is a reproducibility check, not a model run. Real-model runs use `scripts/demo_live.sh` with the judge's own key from environment variables. Pin line: 0.1.24, fall back to 0.1.22 if the real-model smoke fails. Commands follow INTERFACES "W4" (includes `--patterns`). Real-model results are "TODO: measured on real model run". License: "TODO: license to be decided". Includes "Dependencies and licenses" and a security reporting line (OpenMinion SECURITY.md or privately to the hackathon team).
- `docs/ARCHITECTURE.md`: design §3 diagram in English, pre-A / A / merge / B / C flow, why one `Agent.run` per issue (spike facts), gate rule order matching `policy.py`, secret-pattern rule matching `secret_scan.merge`, V1–V4, output files, run environment (D-9).
- `BUILDING_BLOCKS_TESTED.md`: proposal §8.1 table filled from spike-d0.md and HANDOFF-w5.md, labelled "Verified with local mock" / "Verified from source" / "Not tested yet". Includes the model/provider notes table.
- `WHAT_WE_LEARNED.md`: 13 observations with suggested changes. Severity left as TODO.
- `scripts/demo_live.sh`: `set -euo pipefail`; checks `OPENMINION_PROVIDER`, `OPENMINION_MODEL`, and the key variable (`CORTENSOR_API_KEY` for cortensor-portal, else `OPENAI_COMPATIBLE_API_KEY`, overridable with `OPENMINION_KEY_VAR`) without printing values. Temporary `OPENMINION_HOME` and working dir under `/tmp`, fixtures and policies copied there, `PYTHONPATH=<repo>/src`. Runs setup, `doctor --check-turn`, run, verify, follow-up, verify; copies `out-live/` and `out-live-followup/` back to the repo root on exit and deletes the temp dirs.

## Test

- `bash -n scripts/demo_live.sh`: OK. shellcheck is not installed.
- Ran only the env-check paths (no provider var, empty key, invalid key var name): each exits 1 with a message and no key value. The script was not run against any provider (no keys exist).
- grep for personal paths and hype words in the new files: none found.

## Open questions

1. `src/triagegate/{agent_factory,runner,report,recorder,tools,verify,cli}.py` and `scripts/demo_offline.sh` do not exist on this branch yet. README code pointers and command flags follow INTERFACES.md and design §3.3; check them after W1/W3/W4/W5 merge.
2. README "Setup" uses `pip install -e .` after `pip install -r requirements.txt`, since `requirements.txt` does not install the package. If W4 prefers another method, update Setup. `demo_live.sh` sets `PYTHONPATH` so it works either way.
3. `openminion setup` for non-Portal providers: the script passes `--base-url` only when `OPENMINION_BASE_URL` is set. Whether setup needs other flags for a given provider, and whether `doctor --check-turn` prints anything sensitive, is not verified.
4. `.gitignore` should include `out-live/` and `out-live-followup/` (W0 owns it).
5. The design §6.1 example shows I-107 with `labels: []`; `secret_scan.merge` keeps the model's labels. The docs describe the code behaviour and do not show I-107 labels.
6. The "verify output (offline replay)" block in the README is TODO until the runner is merged.
7. Severity column in WHAT_WE_LEARNED.md is TODO pending real-model runs.
