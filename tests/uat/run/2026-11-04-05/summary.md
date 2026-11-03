# Story 4.6 UAT run 2026-11-04-05

The three Story 4.6 cases, in order, on the Tart VM `factory-lab`. Every case passes as written:
29 checks, 29 PASS, 0 FAIL, 0 BLOCKED.

No product defect was found. No real Claude Code turn was started: each case runs the real
`celestia-hook pre-tool-use` from a registered pane. No real GitHub, keychain, product repo or User
tmux server was touched.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, headless (`tart-box start`), `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `ebb5b766a058fa786a6a8db392b8549543c71284` (`feat/4-6-hide-holdout-scenarios`), 51 modified paths in the working tree |
| Sync point | the host working tree. `shasum -a 256` matched host and guest for `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py` (`afcaab1a…`), `runtime/settings/validator.json` (`6a2fb8ab…`), `runtime/celestia/apps/hook_app.py` (`398b95c2…`) and `TC-4.6-01-a-dev-read-of-a-holdout-is-cf203.md` (`d0f6d97e…`) |
| Guest toolchain | `node v26.10.0`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8` |
| Boot | headless. No desktop step was used: every assertion is settled by a hook answer, a record, a file or a tmux-free command |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-05` → host `tests/uat/run/2026-11-04-05/evidence` (56 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in each Given, `stop-harness.sh` in each Cleanup |
| VM at the end | running, as told. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, `tmux -L celestia` answers `no server running` |

Notes on the run:

1. Each case ran in phases: the Given block, its checks, the When block, its checks, then Cleanup. The
   blocks were extracted verbatim from the case file into `tc-46NN-{given,when,when1,when2}.sh`;
   `PROJECT_ROOT` and `RUN_DIR` were the only substitutions. `evidence/tc-46NN-<phase>.txt` is the
   block's own output.
2. A check passes when its output equals the expected text. `evidence/tc-46NN-<phase>-checks.log` holds
   the command, the expected text and the observed text for every check.
3. `evidence/runner.log` holds the last case only: every `start-harness.sh` writes that one path.
   `evidence/gh-calls.jsonl.prev` files are the rotated stand-in logs of the earlier cases.
4. The `guard.alert` rows carry a `time` of `2026-11-03T20:2xZ`; the guest clock is UTC and behind the
   host's local date. It does not affect any assertion.
5. The precondition that the installed deploy carries this Story's `check_tool_use_usecase.py` holds by
   construction: `setup.py` copies `$PROJECT_ROOT/runtime` into the deploy. The `CF203` deny answer is
   the observable proof that the new code ran, and the host and guest copies of that file matched
   (`afcaab1a…`).

## Result

| Case | Result | The observation that decided it | Checks |
| --- | --- | --- | --- |
| TC-4.6-01 | PASS | `PreToolUse deny True` with `CF203 Holdout Scenarios are hidden from your Role`, one `guard.alert` `holdout-read` on `…/holdouts/HS-07.md` with no holdout text, `holdout_read=True`, one `factory-wake` in the DM bell, holdout text intact | 11/11 |
| TC-4.6-02 | PASS | `deny True` for `cat …/HS-07.md`, one `guard.alert` `holdout-read` with tool `Bash` and target `cat`; the `ls -la` call whose `description` names the holdout exits 0 with no output and writes no alert | 8/8 |
| TC-4.6-03 | PASS | The Validator's `Read` and `Bash` exit 0 with empty output, no alert, `holdout_read=False`; the six non-Validator templates carry both deny rules and `validator.json` carries none | 10/10 |

Counts: 3 PASS, 0 FAIL, 0 BLOCKED. 29 checks ran, 29 PASS.

## Failures

None. No product defect and no case defect stopped an assertion.

Two defects in this run's own runner were found and fixed before the result was recorded. Neither is a
case or product defect, and both are excluded from the counts above:

- The first attempt at TC-4.6-01 ran the Given and When blocks in one script, so the two Given checks
  that expect an empty bell and no alert read the state after the deny. They reported
  `test ! -s …/delivery-manager.bell; echo $?` = `1` and alert count = `1`. The case was rerun in
  phases from a fresh harness and passed 11/11.
- The TC-4.6-03 full-output check compared the two exit lines against the same text plus a trailing
  newline, so it reported a difference that was not there. The check drops the trailing newline after
  the fix.

One weakness in the cases, not counted as a failure: TC-4.6-03's settings check prints its table twice,
because the block pipes it through `tee` and then `cat`s the file. The `grep -c` counts still read the
file once, so the duplication changes no assertion.
