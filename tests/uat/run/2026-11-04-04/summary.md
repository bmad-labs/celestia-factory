# Story 4.5 UAT run 2026-11-04-04

The eight Story 4.5 cases, in order, on the Tart VM `factory-lab`, after the case-setup fix that followed
run `2026-11-04-03`. Every case passes as written: 84 checks, 84 PASS, 0 FAIL, 0 BLOCKED.

The six failures of run `2026-11-04-03` had one case defect: the pane line ran after
`start-harness.sh fresh` killed the tmux server, so no `factory` session existed. Each pane case now
creates that session before its first `new-window`, and all six pass with no other change.

No product defect was found. No real Claude Code turn was started. No real GitHub, keychain, product repo
or User tmux server was touched.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab` with the GUI window, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `9099383124b702304bd3117219346e5c8ec25a1f` (`docs(uat): use the guest desktop when a case needs it`), on `feat/4-5-read-build-result-and-open-story-pr`, 33 modified paths in the working tree |
| Sync point | the host working tree. `shasum -a 256` matched host and guest for `runtime/celestia/shared/domain/rules/build_result.py` (`51420a6e…`), `tests/uat/harness/story-3-7/write-session.py` (`eafc80ce…`), `tests/uat/harness/story-3-7/start-harness.sh` (`24d4ff69…`), `TC-4.5-01-…md` (`7d96e550…`) and `TC-4.5-08-…md` (`59715b63…`) |
| Guest toolchain | `node v26.10.0`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8` |
| Boot | GUI window. No desktop step was used: every assertion is settled by a record, a file, tmux text or the `gh` stand-in log |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-04` → host `tests/uat/run/2026-11-04-04/evidence` (84 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in each Given, `stop-harness.sh` in each Cleanup |
| VM at the end | running, as told. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, `tmux -L celestia` answers `no server running` |

Notes on the run:

1. Each case ran from one generated script: the Given, When and Cleanup blocks of the case file copied
   verbatim, one check call per `(verify: …)` assertion, and the script's own output kept as
   `evidence/tc-45NN-run.txt`. `PROJECT_ROOT` and `RUN_DIR` were the only substitutions.
2. A check passes when the command's output equals the expected text, or when its last printed line does.
   Two case lines name the exit code of a `cmd; echo $?` pair (`TC-4.5-07` W2, `TC-4.5-08` G3), so the
   last-line rule is what those lines mean. The full output stays in the run log.
3. `evidence/runner.log` holds the last case only: every `start-harness.sh` writes that one path.
4. The product runner for `/Users/admin/uat/celestia-factory-test` (pid 477) was already running before
   this run. It is not from these cases and was left alone.

## Result

| Case | Result | The observation that decided it | Checks |
| --- | --- | --- | --- |
| TC-4.5-01 | PASS | One `run.build-result` `in-review` with the claim's `sha` as `baseline_revision`, one `build-result` item for `delivery-manager`, the run still `building`, `session.ended story-end` = 1, notice = 1 | 12/12 |
| TC-4.5-02 | PASS | One `blocked` result, reason `status stayed in-progress: no flip to in-review`, one DM item, no state move | 11/11 |
| TC-4.5-03 | PASS | One `blocked` result, reason names `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, one DM item, no state move | 11/11 |
| TC-4.5-04 | PASS | One `blocked` result, reason names both `spec-4-5-build.md` and `spec-4-5-second.md`, one DM item, no state move | 11/11 |
| TC-4.5-05 | PASS | One pass committed the seeded log (`57c7194 state: 2026-11-03T18:57:57…`), kept one `run.build-result`, moved no state, started no session | 9/9 |
| TC-4.5-06 | PASS | One pass re-dispatched the `claimed` Story: window `Domain 1 Dev Agent` at `/private/tmp/cfuat-37/home/work/lab-1/story-4-5`, one `lab-1-dev` session, no result, still `claimed` | 9/9 |
| TC-4.5-07 | PASS | `git status` clean after the read, both files in `runs/4-5/`, `evidence` names both, `dirty: false` | 9/9 |
| TC-4.5-08 | PASS | `push_exit=0`, one `gh pr create` on `staging`, title `4-5: read the build result`, body holds `Closes #40` after the plain summary | 12/12 |

Counts: 8 PASS, 0 FAIL, 0 BLOCKED. 84 checks ran, 84 PASS.

## Failures

None. No product defect and no case defect stopped an assertion.

Two weaknesses in the cases, neither counted as a failure:

- `TC-4.5-05` W2a compares `tmux list-windows` before and after. No tmux server runs during that case, so
  both files hold the same `no server running` line and the diff passes without proving anything. The
  session count (W2b) carries that check.
- `TC-4.5-08` G4 is an or-group: `test -f "$UAT_GH_LOG"; echo $?` prints `0`, because
  `start-harness.sh fresh` creates an empty log, so the first branch never applies. The second branch
  (`grep -c '"pr", "create"'` prints `0`) is what proves no PR existed. Both were recorded in the run log.
