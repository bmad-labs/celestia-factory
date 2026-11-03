# Story 4.2 UAT run 2026-11-03-10

The six Story 4.2 cases, rerun in order 01 → 06 on the Tart VM `factory-lab` after the TC-4.2-04 and
TC-4.2-06 material corrections and the `fake-gh.py` `--single-select-option-id` fix. Every case ran as
written: only `PROJECT_ROOT` and `RUN_DIR` were substituted. All six pass.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, `Model Identifier` `VirtualMac2,1`, `Apple M5 (Virtual)` |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `8335883ae6a30d854e44924e276a7307b3a9a355` (`merge: Story 4.1, create and close named Labs`), 41 modified or untracked paths in the working tree when the run ended |
| Sync point | the host working tree. `rsync -rcn --delete` host → guest (excluding `.git`, `_input`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.factory-runtime`) reports no content difference, only skipped non-regular files (`.venv/bin/python*`, skill symlinks, one old run folder's `home` symlink) |
| Guest toolchain | `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8`, `git 2.39.5` |
| Run folder | guest `/tmp/cfuat-run/2026-11-03-10` → host `tests/uat/run/2026-11-03-10/evidence` (59 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in every Given, `stop-harness.sh` in every Cleanup; `fake-gh.py:152-155` now stores `--single-select-option-id` |
| VM at the end | running, as told. The harness is stopped: `/tmp/cfuat-37` is gone and the private tmux server `tmux -L celestia` reports `No such file or directory` |

Method note: each case ran as one `bash` process, with the file's code blocks and its `verify:` lines
executed in document order, so the Given, the When and the Cleanup share the shell that `env.sh` binds
(`SESSION_PID=$$`, `env.sh:16`). TC-4.2-04 keeps its own shell as the User and claims from the
`$RUN_DIR/dm-claim.sh` child, as its corrected material says. Preconditions were checked by hand before
each case: the VM on, `uv`/`git`/`tmux`/`python3` present, `$RUN_DIR/evidence/` present, `/tmp/cfuat-37`
absent.

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.2-01 | PASS | The claim answered `ok CF000` with `from: null`, `to: claimed`, and the Story log held exactly one `run.state-changed delivery-manager None claimed lab-1 True 0 0` whose `id` is the answer's `record_id` — 8/8 checks | `evidence/tc-4201-console.txt`, `tc-4201-claim.json`, `tc-4201-fields.txt`, `tc-4201-state.jsonl`, `tc-4201-staging-sha.txt`, `tc-4201-harness.txt`, `tc-4201-session.txt` |
| TC-4.2-02 | PASS | `4-9` answered `refused CF411` with `factory-plan.yaml` in the message, `runs/4-9/` absent (`grep -c '^4-9$' runs.txt` → `0`) and no record under `runs/` naming `4-9` — 5/5 checks | `evidence/tc-4202-console.txt`, `tc-4202-claim.json`, `tc-4202-runs.txt`, `tc-4202-harness.txt`, `tc-4202-session.txt` |
| TC-4.2-03 | PASS | Four refusals `CF413`, each naming the failed check (`approved_by`, `depends_on`, `touches`, `holder`), and the Story log still held its one seeded `parked` move — 7/7 checks | `evidence/tc-4203-console.txt`, `tc-4203-checks.txt`, `tc-4203-approved-by.json`, `tc-4203-dependency.json`, `tc-4203-touches.json`, `tc-4203-held.json` |
| TC-4.2-04 | PASS | The User's `celestia pause` exited 0 and `control.json` read `"paused": true`; the DM child's claim was `refused CF410` and wrote no run file (`state-exit=1`); `celestia resume` exited 0, and the same claim then answered `ok None claimed` for one `1 delivery-manager lab-1 claimed` record — 10/10 checks | `evidence/tc-4204-console.txt`, `tc-4204-pause.txt`, `tc-4204-control-paused.json`, `tc-4204-claim-paused.json`, `tc-4204-state-after-paused.txt`, `tc-4204-resume.txt`, `tc-4204-control-resumed.json`, `tc-4204-claim-resumed.json`, `tc-4204-state.jsonl`, `tc-4204-session.txt` |
| TC-4.2-05 | PASS | The day at 23/25 answered `refused CF408`, the window at `used_pct` 95 answered `refused CF409`, and each refusal left no run file (`state-exit=1` twice) — 8/8 checks | `evidence/tc-4205-console.txt`, `tc-4205-budget-read.json`, `tc-4205-claim-budget.json`, `tc-4205-state-after-budget.txt`, `tc-4205-window-read.json`, `tc-4205-claim-window.json`, `tc-4205-state-after-window.txt` |
| TC-4.2-06 | PASS | The Dev claim was `refused CF303`, `merged` → `claimed` was `refused CF302`, the log kept its one seeded move, and the board write answered `accepted \| Story 4-2 is Done on the board` with `request.done outside_key board-status:4-2:Done`, board item `ITEM_1` on `PVTF_status` as `PVTSS_done`, sent as `--single-select-option-id PVTSS_done` — 10/10 checks | `evidence/tc-4206-console.txt`, `tc-4206-claim-dev.json`, `tc-4206-claim-merged.json`, `tc-4206-state-lines.txt`, `tc-4206-board.json`, `tc-4206-requests.jsonl`, `tc-4206-board-state.json`, `tc-4206-item-edit.jsonl`, `tc-4206-dev-session.txt`, `tc-4206-dm-session.txt` |

Counts: 6 PASS, 0 FAIL, 0 BLOCKED. 48 checks ran, 48 PASS, 0 FAIL. No product defect was found, so
the rerun closes the two failures of run `2026-11-03-09`: TC-4.2-04 passes with the two-caller material,
and TC-4.2-06 passes with the `fake-gh.py` option-id storage in place.

## Failures

None.

What the run shows, in one line each:

- `can_claim` reads the plan first (`CF411`, 02), then the four readiness checks (`CF413`, 03), then the
  pause (`CF410`, 04), then the two 90 % guards (`CF408`, `CF409`, 05), and writes nothing on a refusal.
- A claim that passes writes one `run.state-changed` with the `origin/staging` SHA and both counters at 0
  (01, 04).
- `Run.move` refuses the wrong writer (`CF303`) and a move the canon table lacks (`CF302`), writing
  nothing (06).
- `celestia board status` writes the single-select option id `PVTSS_done` and records one `request.done`
  with `outside_key` `board-status:4-2:Done` (06).

## Cleanup state

Every case ran its Cleanup. The last `tc-4206-console.txt` shows `home_removed=0` and the harness gone;
`/tmp/cfuat-37` does not exist and no `celestia` tmux server is left. TC-4.2-04 also removed its
`$RUN_DIR/dm-claim.sh`. The VM stays running.
