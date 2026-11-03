# Story 4.7 UAT run 2026-11-04-06

The nine Story 4.7 cases, in order, on the Tart VM `factory-lab`. One case passes as written, six fail,
and two stay BLOCKED. No product defect was found: every failure is a defect in the case file, and a
diagnostic run of each failing case with that defect bypassed shows the product doing what the Story asks.

53 checks ran: 39 PASS, 14 FAIL, 1 BLOCKED (the compose check, because the guest has no Docker). The two
BLOCKED cases did not run their When blocks.

No real Claude Code turn was started. No real GitHub, keychain, product repo or User tmux server was
touched, except TC-4.7-08's Given, which edits and then restores the guest's own scratch repo config.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, headless (`tart-box start`), `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `aa7c84f8dfd77c1b890593ba0bff53c3d4bdf3d5` (`feat/4-7-app-validator`, `merge: Story 4.6, hide holdouts from every Role but the Validator`), 54 modified paths in the working tree |
| Sync point | the host working tree. `shasum -a 256` matched host and guest for `runtime/celestia/shared/domain/rules/record_files.py` (`ffc79393…`), `runtime/celestia/modules/control/usecases/load_app_environment_usecase.py` (`464ac8b4…`), `tests/uat/harness/story-3-7/setup.py` (`a94b14b5…`) and `TC-4.7-04-the-app-starts-from-a-clean-checkout.md` (`1e32ceea…`) |
| Guest toolchain | `node v26.10.0`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8`, `lsof 4.91`; **no `docker`** |
| Boot | headless. No desktop step was used: every assertion is settled by a CLI answer, a record, a file or a process state, so no case needed `cua-vm` (`AGENTS.md` §15) |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-06` → host `tests/uat/run/2026-11-04-06/evidence` (125 files, 38 of them in `evidence/diag/` for the diagnostic runs) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in each Given, `stop-harness.sh` in each Cleanup |
| VM at the end | running, as told. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, no listener in 4100-4399, `tmux -L celestia` answers `no server running` |

How a case was run: each fenced `bash` block of the case file was extracted to
`/tmp/cfuat-run/2026-11-04-06/blocks/tc-47NN-<n>.sh` and run verbatim with `PROJECT_ROOT` and `RUN_DIR`
supplied from outside. Nothing else was substituted. A check passes when its output equals the expected
text. `evidence/tc-47NN-run.log` holds the block output and every check with its command, expected text
and observed text.

## Result

| Case | Result | The observation that decided it | Checks |
| --- | --- | --- | --- |
| TC-4.7-01 | PASS | Two calls with one `request_id` answered `ok ok True` with the same `record_id` (`01a1a37c-…`), exit 0 twice, and `holdouts.jsonl` holds one `holdout.result` from `lab-1-validator` with exactly `result, scenario_id, sha, story_id, target` and no Scenario text | 8/8 |
| TC-4.7-02 | FAIL | The staging record, both `CF101` refusals and the `CF201` refusal are right, but the case expects `dev_exit=0` for a `CF201` refusal; the CLI exits 3, which is the design's code for `refused` | 8/9 |
| TC-4.7-03 | FAIL | The case seeds no plan holding Story `4-7`, so `celestia run set` refuses both callers with `CF411` before the move; the When block also copies `$STATE`, which only the Given block sets, so no state evidence was written | 3/8 |
| TC-4.7-04 | FAIL | `git worktree add --detach "$VALIDATOR" "$SHA"` fails `fatal: invalid reference`: the harness work clone never fetched the branch the case just pushed. The app never ran | 2/6 |
| TC-4.7-05 | FAIL | Same `invalid reference` in the Given, so the app never ran; the port-range part of the case was not reached | 3/5 |
| TC-4.7-06 | FAIL | Same `invalid reference`, so no `.app` worktree and no start log; the Help Request itself opened at step `lab` for `4-7` with `app-start-…log` in `blocked` | 5/6 |
| TC-4.7-07 | FAIL | Same `invalid reference`, so no app, no `.runs/` and no start log; `log_kept=1` fails on a log that was never created. The compose check is BLOCKED (no Docker) | 8/9 |
| TC-4.7-08 | BLOCKED | The Given passes (config names the key, no `secrets/app.env`), but the guest's deployed runtime has no app-env step, so `celestia start` would not refuse `CF604`; it would launch five real Claude Code sessions | 2/2 given |
| TC-4.7-09 | BLOCKED | The relay is one `SendMessage` from a live Delivery Manager turn, at the User's provider cost | not run |

Counts: 1 PASS, 6 FAIL, 2 BLOCKED. 53 checks ran, 39 PASS, 14 FAIL, 1 BLOCKED check.

## Failures

No product defect. Every failure below is a defect in the case file; the command and the observed line
are quoted as they appear in `evidence/tc-47NN-run.log`.

### TC-4.7-02: a refusal's exit code (case defect)

`TC-4.7-02-…md:106` asserts `cat "$RUN_DIR/evidence/tc-4702-dev.exit"` prints `dev_exit=0`.
Observed:

```
dev_exit=3
{"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}
```

`designs/01-project-structure/error-codes.md:60-64` maps `refused` to exit code 3, and
`runtime/celestia/utils/error_codes.py:12-17` holds `Status.REFUSED: 3`. The product is right; the case's
expected value is wrong.

### TC-4.7-03: no plan holding Story 4-7, and an unset `$STATE` (two case defects)

`TC-4.7-03-…md:35-58` seeds only `runs/4-7/state.jsonl`. `celestia run set` reads the Story from the
plan (`modules/story/usecases/set_run_state_usecase.py:141`: "Every other move needs plan membership too
(`CF411`)"). Observed for both the Validator and the Dev Agent:

```
validating_exit=3
{"status": "refused", "code": "CF411", "message": "4-7 is not a Story in .ai-aftifacts/implementation-artifacts/factory-plan.yaml; add it to the plan, or use an id the plan has"}
```

The Given must also seed a plan that holds `4-7` in the clone the plan is read from
(`work/staging/.ai-aftifacts/implementation-artifacts/factory-plan.yaml`).

Second defect: `TC-4.7-03-…md:106` runs `cp "$STATE" …`, but `$STATE` is set only in the Given block, so
the When block's copy failed:

```
cp: : No such file or directory
```

### TC-4.7-04, -05, -06, -07: the pushed commit is not in the work clone (case defect, four cases)

Each Given clones `$UAT_ORIGIN` into `$RUN_DIR/tc-47NN-seed`, commits, pushes `story/4-7-app`, then runs
`git -C "$FACTORY_HOME/work" worktree add --quiet --detach "$VALIDATOR" "$SHA"`. The harness work clone
(`tests/uat/harness/story-3-7/setup.py:188-201`) is a plain clone of the bare origin and is never
fetched after that push. Observed in all four cases:

```
fatal: invalid reference: c6cf139ef9d6b8c5eadb597aa4b88d92d8e3bdc6   (TC-4.7-04)
fatal: invalid reference: c652d1f68a04cf2ff3263c8a6f370626f42afd00   (TC-4.7-05)
fatal: invalid reference: e74a202cb1c0b28501a3c51df1acc44fb720ce6e   (TC-4.7-06)
fatal: invalid reference: fef521e40018e48275158f0d925d6daa42dab792   (TC-4.7-07)
```

One line fixes all four: `git -C "$FACTORY_HOME/work" fetch --quiet origin` after the push.

The rest of each case then fails downstream of it: TC-4.7-04 has no `lab-1/validator` worktree, so no
`?? dirty.txt`, no `.app`, no `app-env.txt`; TC-4.7-05 starts no app, so `tc-4705-proof.txt` is missing
and its "listener in the Lab range is gone" check passes on a file that was never written; TC-4.7-06 has
no `.app`, so the `../app-start-….log` redirection fails (`permission denied`) and `first_exit=1` and
`second_exit=1` are the shell's answer, not the app's, and `tc-4706-start.log` does not exist; TC-4.7-07 has
no `.app` and no `.runs/`, so `runs_left=1` and `app_alive=1` pass vacuously and `log_kept=1` fails.

### TC-4.7-06: the log assertion names the wrong file (case defect)

`TC-4.7-06-…md:105` greps `tc-4706-start.log` for `start attempt failed`. The case's own `start.sh`
writes that line to `start-attempts.log`, and the start log holds only the command's stdout and stderr,
which is empty. Observed:

```
grep -c 'start attempt failed' "$RUN_DIR/evidence/tc-4706-start.log"   →  (no output, file exists and is empty)
```

`grep -c 'start attempt failed' start-attempts.log` is the file the case means.

### TC-4.7-08: the start cannot be reached on this guest (BLOCKED)

`celestia start` deploys the runtime of the product repo's `main` and then runs `control.start`. The
guest's deployed runtime is `8eda3c9c8e02…` (deployed 2026-11-02), and `origin/main` of
`bmad-labs/celestia-factory-test` is `37d1eae`; neither tree has `load_app_environment_usecase.py` and
`start_factory_usecase.py` mentions no app env. Evidence: `evidence/tc-4708-deployed-runtime.txt`.

So the first When would not answer `CF604`: the start would pass the app-env step and go on to launch the
five shared Agents, each a real Claude Code 2.1.308 session at the User's provider cost. This run may not
spend a real turn, so both When blocks were left unrun. The case is BLOCKED until the guest's product
repo `main` carries the Story 4.7 runtime.

### TC-4.7-09: needs a real Delivery Manager turn (BLOCKED)

As written in the case file: the relay is one `SendMessage` from a live Delivery Manager session. Not run.

## Diagnostics (not case results)

Four failing cases were re-run once with only the defect above bypassed, to show whether the product or
the case is wrong. Each diagnostic is the case's own blocks plus one line, and its log is
`evidence/diag/tc-47NN-diag.log`. These runs are not case results and are not in the counts above.

| Case | Change | Result |
| --- | --- | --- |
| TC-4.7-04 | `git -C "$FACTORY_HOME/work" fetch --quiet origin` after the push | 6/6 PASS: the app ran from the committed SHA `cf8e5475e323…`, `dirty_in_app=1`, `PORT_BASE=4100`, `DB=lab-1`, `PROJECT=lab-1`, `SECRET=s3cr3t value`, and `app_start_command = "sh start.sh"` came from the SHA's own tree |
| TC-4.7-05 | the same fetch, and the Given and When in one shell so the two listeners outlive the Given | 4/4 PASS: 4105 freed, 4300 still held by pid `7377`, `started on 4100` |
| TC-4.7-06 | the same fetch | the Help Request checks pass; the log check still fails, because that assertion names the wrong file |
| TC-4.7-07 | the same fetch | 7/7 PASS: `fail` recorded `ok`, `runs_left=1`, `app_alive=1`, `log_kept=0`, no `.app` worktree row; the compose check stays BLOCKED (no Docker) |

A note on method: TC-4.7-05 is the only case that needs two blocks to share background state. Run as
separate shells, the Given's two `python3 … sleep 300` listeners get `SIGHUP` when that shell exits, so
the When finds no listener. The case's own text assumes one terminal; the diagnostic ran the Given and
When in one shell for that reason.

## State left behind

- `/tmp/cfuat-run/2026-11-04-06` holds the blocks, the temp JSON and the evidence. Nothing else.
- `/tmp/cfuat-37` is removed by each `stop-harness.sh`; no runner, tmux window, app or listener from this
  run survives.
- TC-4.7-08's Given changed the guest scratch repo's `app_env_keys` and its Cleanup restored the file
  (`app_env_keys = []`); the keychain item was never added and `secrets/app.env` does not exist.
- The VM is left running, as told.
