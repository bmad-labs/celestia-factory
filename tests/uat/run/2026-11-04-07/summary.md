# Story 4.7 UAT run 2026-11-04-07

The nine Story 4.7 cases, in order, on the Tart VM `factory-lab`, after the case material was corrected.
Seven cases pass, one fails on one check (a case-ordering defect, not a product defect), and one stays
BLOCKED. TC-4.7-07's compose check is BLOCKED because the guest has no Docker.

63 checks ran: 61 PASS, 1 FAIL, 1 BLOCKED. TC-4.7-09 did not run its When blocks.

No real Claude Code turn was started. No real GitHub, product repo or User keychain was touched. The
only keychain use is TC-4.7-08's own scratch service `celestia.acme-uat37.app-env` in the guest.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, headless (`tart-box start`), `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 (`Apple M5 (Virtual)`) |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `aa7c84f8dfd77c1b890593ba0bff53c3d4bdf3d5` (`feat/4-7-app-validator`, `merge: Story 4.6, hide holdouts from every Role but the Validator`), 56 modified paths in the working tree |
| Sync point | the host working tree. `shasum -a 256` matched host and guest for `runtime/celestia/shared/domain/rules/record_files.py` (`ffc79393…`), `runtime/celestia/modules/control/usecases/load_app_environment_usecase.py` (`464ac8b4…`), `tests/uat/harness/story-3-7/setup.py` (`a94b14b5…`) and `TC-4.7-04-the-app-starts-from-a-clean-checkout.md` (`dd18c4c5…`) |
| Guest toolchain | `node v26.10.0`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8`, `lsof 4.91`; **no `docker`** |
| Boot | headless. Every assertion is settled by a CLI answer, a record, a file or a process state, so no case used `cua-vm` (`AGENTS.md` §15) |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-07` → host `tests/uat/run/2026-11-04-07/evidence` (86 files, 4 in `evidence/diag/`) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in each Given, `stop-harness.sh` in each Cleanup |
| Environment note | an SSH session starts with the guest login keychain locked, so `run.sh` unlocks it (`security unlock-keychain -p admin`) before a block. A logged-in desktop has it unlocked. This is the only environment step outside the case text. |
| VM at the end | running, as told. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, no listener in 4105 or 4300, no `sleep 600`, `tmux -L celestia` answers `no server running` |

How a case was run: each fenced `bash` block of the case file was extracted to
`/tmp/cfuat-run/2026-11-04-07/blocks/tc-47NN-<n>.sh` and run verbatim with `PROJECT_ROOT` and `RUN_DIR`
supplied from outside. Nothing else was substituted. A check passes when its output equals the expected
text.

## Result

| Case | Result | The observation that decided it | Checks |
| --- | --- | --- | --- |
| TC-4.7-01 | PASS | Two calls with one `request_id` answered `ok ok True` with the same `record_id`, exit 0 twice, and `holdouts.jsonl` holds one `holdout.result` from `lab-1-validator` with exactly `result, scenario_id, sha, story_id, target` and no Scenario text | 8/8 |
| TC-4.7-02 | PASS | The `staging` record has no `story_id` (`staging False fail`); the two bad shapes are `CF101` (the second names `scenario_id`); the Dev Agent's call is `CF201` at exit 3; the refused calls wrote nothing (`1 ['HS-07']`) | 9/9 |
| TC-4.7-03 | FAIL | The Validator's move wrote `3 lab-1-validator building validating lab-1 3f9a1c2b7d4e…`; the Dev Agent's move exits 3 but answers `CF302`, not the `CF303` the case expects, because the Validator's move already put the run in `validating`. A diagnostic with the Dev call first answers `CF303` | 8/9 |
| TC-4.7-04 | PASS | The app's `HEAD` equals the pushed SHA, `dirty_in_app=1`, and it saw `PORT_BASE=4100`, `DB=lab-1`, `PROJECT=lab-1`, `SECRET=s3cr3t value`; the start command comes from the SHA's tree | 6/6 |
| TC-4.7-05 | PASS | The 4105 listener is gone, the 4300 listener still holds its port (`17900` twice), and the app started (`started on 4100`) | 5/5 |
| TC-4.7-06 | PASS | Both attempts exit 1 and the kept log holds `start attempt failed` twice; one Help Request is open at `lab 4-7` and its `blocked` names the start log (`True`) | 6/6 |
| TC-4.7-07 | PASS (1 BLOCKED) | The Scenario recorded `ok`/`fail_exit=0`; `runs_left=1`, `app_alive=1`, `log_kept=0`, no `.app` worktree row. The compose check is BLOCKED: `docker_present=0` | 10/11 |
| TC-4.7-08 | PASS | The loader refused `CF604` naming `UAT_APP_SECRET` and wrote no `app.env`; with the item present it answered `ok`, wrote mode `600`, one line `UAT_APP_SECRET='a value with a space'`, and sourcing exports the value whole | 9/9 |
| TC-4.7-09 | BLOCKED | Not run: the relay is one `SendMessage` from a live Delivery Manager turn, at the User's provider cost | 0 |

## Failures

### TC-4.7-03: the Dev Agent's refusal is `CF302`, not `CF303`

The When block moves the run as the Validator first, then moves it as the Dev Agent
(`TC-4.7-03-the-validator-moves-the-run-to-validating.md:122-131`). The Validator's move leaves the run in
`validating`, so the Dev Agent's `building → validating` is outside the canon table and the product answers
`CF302` before it compares the writer.

Command (`TC-4.7-03-…md:138`):

```bash
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"])' "$RUN_DIR/evidence/tc-4703-dev.json"
```

Observed: `CF302`. Expected: `CF303`.

Evidence: `evidence/tc-4703-dev.json:1`:

```json
{"status": "refused", "code": "CF302", "message": "This state change is not allowed from the current state"}
```

The product is right for the state it is in: `runtime/celestia/shared/domain/entities/run.py:95-99` looks
up `RUN_STATE_MOVES[(self.state, to)]` first and answers `CF302` when the pair is absent. The canon table
(`designs/README.md:165`) has no `validating → validating` row.

Diagnostic, with the Dev call first on a fresh `building` state (evidence in `evidence/diag/`):

```bash
dev_first_exit=3
{"status": "refused", "code": "CF303", "message": "Another Agent owns this record or state"}
records 2
```

So the product answers `CF303` for the wrong writer and writes nothing. The case must call the Dev Agent
before the Validator's move, or seed a fresh `building` state for the second call. This is a case defect.

## Case-material notes

- TC-4.7-04, -05, -06, -07: the corrected `git -C "$FACTORY_HOME/work" fetch` before the worktree add
  makes the pushed SHA resolvable; all four now reach their assertions.
- TC-4.7-03: the corrected plan seed in `gate/merge/` is read by the runner, and `$STATE` is set in the
  When block; both earlier defects are gone. The remaining defect is the call order above.
- TC-4.7-07: `docker_present=0` is recorded in `evidence/tc-4707-docker.txt`; the other ten checks stand.
- TC-4.7-08: the guest login keychain is unlocked for the block, as a logged-in desktop would have it.
