# Story 4.7 UAT run 2026-11-04-08

One corrected case, TC-4.7-03, on the Tart VM `factory-lab`. The case now calls the Dev Agent first,
from `building`, then the Validator. It passes all seven checks. The other eight Story 4.7 results carry
over from run `tests/uat/run/2026-11-04-07/` unchanged.

Seven of the nine cases pass, one is BLOCKED on a real Delivery Manager turn, and one carries a
BLOCKED compose check because the guest has no Docker. No case failed in this run.

No real Claude Code turn was started. No real GitHub, product repo or User keychain was touched. The
only GitHub calls are the harness stand-in's (`evidence/gh-calls.jsonl`, repo `acme/uat37`).

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, headless (`tart-box start`), `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 (`Apple M5 (Virtual)`) |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `aa7c84f8dfd77c1b890593ba0bff53c3d4bdf3d5` (`feat/4-7-app-validator`, `merge: Story 4.6, hide holdouts from every Role but the Validator`), 56 modified paths in the working tree |
| Sync point | the host working tree. `shasum -a 256` matched host and guest for the corrected case `TC-4.7-03-the-validator-moves-the-run-to-validating.md` (`59fefd63…`), `tests/uat/harness/story-3-7/setup.py` (`a94b14b5…`) and `runtime/celestia/shared/domain/rules/record_files.py` (`ffc79393…`) |
| Guest toolchain | `node v26.10.0`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8`, `lsof 4.91`; **no `docker`** |
| Boot | headless. Every assertion is settled by a CLI answer, a record, a file or a process state, so the case used no `cua-vm` (`AGENTS.md` §15) |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-08` → host `tests/uat/run/2026-11-04-08/evidence` (11 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in the Given, `stop-harness.sh` in Cleanup |
| Environment note | an SSH session starts with the guest login keychain locked, so the block runs after `security unlock-keychain -p admin`. A logged-in desktop has it unlocked. This is the only environment step outside the case text. |
| VM at the end | running, as told. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, no listener in 4105 or 4300, no `sleep 600`, `tmux -L celestia` answers `no server running` |

How the case was run: its three fenced `bash` blocks were extracted to
`/tmp/cfuat-run/2026-11-04-08/blocks/tc-4703-{1,2,3}.sh` and run verbatim with `PROJECT_ROOT` and
`RUN_DIR` supplied from outside. Nothing else was substituted. A check passes when its output equals
the expected text.

## Result

| Case | Result | The observation that decided it | Checks |
| --- | --- | --- | --- |
| TC-4.7-01 | PASS | Carried from `tests/uat/run/2026-11-04-07/`: two calls with one `request_id` answered `ok ok True` with the same `record_id`, exit 0 twice, and `holdouts.jsonl` holds one `holdout.result` with exactly `result, scenario_id, sha, story_id, target` | 8/8 |
| TC-4.7-02 | PASS | Carried from `tests/uat/run/2026-11-04-07/`: the `staging` record has no `story_id`, the two bad shapes are `CF101`, the Dev Agent's call is `CF201` at exit 3, and the refused calls wrote nothing | 9/9 |
| TC-4.7-03 | PASS | This run. The Dev Agent's move exits 3 with `CF303` and leaves the log at two rows; the Validator's move answers `ok` and appends one `run.state-changed` reading `3 lab-1-validator building validating lab-1 3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345` | 7/7 |
| TC-4.7-04 | PASS | Carried from `tests/uat/run/2026-11-04-07/`: the app's `HEAD` equals the pushed SHA, `dirty_in_app=1`, and it saw `PORT_BASE=4100`, `DB=lab-1`, `PROJECT=lab-1`, `SECRET=s3cr3t value` | 6/6 |
| TC-4.7-05 | PASS | Carried from `tests/uat/run/2026-11-04-07/`: the 4105 listener is gone, the 4300 listener still holds its port, and the app started on 4100 | 5/5 |
| TC-4.7-06 | PASS | Carried from `tests/uat/run/2026-11-04-07/`: both attempts exit 1, the kept log holds `start attempt failed` twice, and one Help Request is open at `lab 4-7` naming the start log | 6/6 |
| TC-4.7-07 | PASS (1 BLOCKED) | Carried from `tests/uat/run/2026-11-04-07/`: the Scenario recorded `ok`/`fail_exit=0`; `runs_left=1`, `app_alive=1`, `log_kept=0`, no `.app` worktree row. The compose check is BLOCKED: `docker_present=0` | 10/11 |
| TC-4.7-08 | PASS | Carried from `tests/uat/run/2026-11-04-07/`: the loader refused `CF604` naming `UAT_APP_SECRET` and wrote no `app.env`; with the item present it answered `ok`, wrote mode `600`, one line `UAT_APP_SECRET='a value with a space'`, and sourcing exports the value whole | 9/9 |
| TC-4.7-09 | BLOCKED | Not run: the relay is one `SendMessage` from a live Delivery Manager turn, at the User's provider cost | 0 |

## Failures

None in this run. The earlier TC-4.7-03 failure is closed: with the Dev Agent's call first, the product
answers `CF303` as the case expects.

## Case-material notes

- TC-4.7-03: the reordering is the whole fix. The Given's plan seed, the `$STATE` set inside the When,
  and the two panes are all reached. The Dev call now lands while the run is still `building`, so the
  canon table has the pair and the writer comparison decides, not `CF302`.
- The Dev call wrote nothing: `evidence/tc-4703-dev-state.jsonl` holds two rows, the seed alone.
- TC-4.7-07: `docker_present=0` is recorded in `tests/uat/run/2026-11-04-07/evidence/tc-4707-docker.txt`.
- A guest `runner_app.py` for the scratch product repo `/Users/admin/uat/celestia-factory-test` was
  already running before this case started (pid 618). It is not this case's process and was left alone.
