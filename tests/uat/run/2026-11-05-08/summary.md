# UAT run 2026-11-05-08 — Story 5.5 rerun (three corrected cases)

## Environment

- **Guest**: Tart VM `factory-lab`, macOS 15.7.7, host name `Manageds-Virtual-Machine.local`, user `admin`, reached over SSH with `~/.ssh/factory_lab`. `tart-box status` at run start: `tart-box: factory-lab is running (pid 18636) at 192.168.64.50`.
- **Headless**: the run used `tart-box start`. No `gui` or `vnc` boot, no desktop step, no `cua-vm` call.
- **Guest checkout**: `/Users/admin/celestia-factory` (rsync copy, no `.git`, so no guest SHA). Paths substituted in the cases: `PROJECT_ROOT=/Users/admin/celestia-factory`, `RUN_DIR=/tmp/cfuat-run/2026-11-05-08`.
- **Host checkout**: `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `12d34a9c6450b2d5aaa5e632cd922d1c31c90228`, working tree dirty (13 modified, 7 untracked — the Story 5.5 build).
- **Sync point**: `shasum -a 256` gave one value on host and guest for these seven files: `runtime/celestia/shared/domain/rules/can_claim.py` (`ed68e3c2…`), `runtime/celestia/shared/domain/rules/escalation.py` (`2d8f357e…`), `runtime/celestia/modules/story/usecases/set_run_state_usecase.py` (`313d6650…`), `runtime/celestia/shared/domain/entities/run.py` (`f1786cef…`), and the three `TC-5.5-0[1-3]` case files (`071de70b…`, `c071c353…`, `6ad0c969…`).
- **Harness**: `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, real `runner_app.py`, `fake-gh.py` stand-in. No real GitHub, keychain, product repo or Claude Code turn.

## Results

| Case | Verdict | Checks | Evidence |
| --- | --- | --- | --- |
| TC-5.5-01 The fifth Review Cycle is allowed and the sixth is refused | PASS | 19/19 | `evidence/tc-5501-driver.log`, `evidence/tc-5501-refusal.txt`, `evidence/tc-5501-tail-facts.txt` |
| TC-5.5-02 The rescue Escalation reaches the User | PASS | 12/12 | `evidence/tc-5502-driver.log`, `evidence/tc-5502-facts.txt`, `evidence/tc-5502-open.json` |
| TC-5.5-03 The parked Story waits and resumes after the answer | PASS | 15/15 | `evidence/tc-5503-driver.log`, `evidence/tc-5503-park-facts.txt`, `evidence/tc-5503-answer-facts.txt`, `evidence/tc-5503-resume-facts.txt` |

Counts: 3 PASS, 0 FAIL, 0 BLOCKED. 46 checks, 46 PASS.

## Failures

None.

## Observations

- The fifth claim from `review_cycle` 4 answered `ok` and wrote `reviewing claimed lab-1` with `review_cycle 5`, `lab_loop 0` (`evidence/tc-5501-fifth-record.json`).
- The sixth claim answered `refused CF413`, exit `3`; the run log stayed at 4 lines (`evidence/tc-5501-lines.diff` is empty). `celestia records tail --record run-state --story-id 5-5 --n 1` answered `tail-move: validating reviewing` and `tail-count: 5` (`evidence/tc-5501-tail-facts.txt`).
- The rescue answered `ok` with `issue: 60`; the `gh issue create` call carried `--label factory:escalation`, `--assignee octocat`, `--repo acme/uat37`, and the code in one fenced block. The record read `escalation.opened delivery-manager rescue`, `link: 5-5 55`, `options: 2`, `default: Story 5-5 waits; other Stories go on False` (`evidence/tc-5502-facts.txt`).
- The park wrote `reviewing parked` with `counters: 5 0` and `parked: True story/5-5-rescue` (`evidence/tc-5503-park-facts.txt`). The User's comment became one `user-reply` item to the Delivery Manager and one wake (`evidence/tc-5503-answer-facts.txt`). The resume wrote `parked claimed lab-1` with `counters: 5 0` (`evidence/tc-5503-resume-facts.txt`).
- Cleanup ran after each case: `stop-harness.sh` printed `home_removed=0` and the scratch home is gone. The `sleep 900` stand-in pid the third case records in `evidence/tc-5503-dm-pid.txt` was killed after the case. No `runner_app.py --home /tmp/cfuat-37` process and no tmux server `-L celestia` is left. The VM stays on, as the run instructions required.
