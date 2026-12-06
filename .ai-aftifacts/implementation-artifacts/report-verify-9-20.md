# Verifier report — Story 9.20

Branch `feat/epic-9-reliability`. Base `42232b306adc71d52e452bf00289ebc27c4532c6`, head
`c92b45d73077c7a69039946a1d566e76da4b30c5`. Story code `a1ab09b9b7cb1aa57c83a3d31cd3d4f659ecf41d`;
`423d8fb7` and `c92b45d7` add only reports, evidence and docs under `tests/uat/run/2026-12-06-04/` — no
file under `runtime/`, `designs/`, `tests/uat/testcases/` or `tests/uat/harness/` changed after the code
commit (`git diff --name-only a1ab09b9..c92b45d7 -- runtime designs tests/uat/testcases tests/uat/harness`
is empty).

No product code, design file or Story spec was edited by this verifier. The two dirty submodule pointers
under `tests/uat/run/2026-11-10-01/` were already there. Another session left uncommitted changes under
`runtime/` while this report was being written; they are not this verifier's work, and every gate, AC and
falsification result below describes committed head `c92b45d7` only.

## 1. Gates

Run once from the repository root.

### 1. `uv run --no-project --with ruff==0.17.3 ruff format --check`

```text
1159 files already formatted
EXIT:0
```

### 2. `uv run --no-project --with ruff==0.17.3 ruff check`

```text
All checks passed!
EXIT:0
```

### 3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`

```text
6800 passed in 401.01s (0:06:41)
EXIT:0
```

### 4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
suites 0
pass 37
fail 0
cancelled 0
skipped 0
todo 0
duration_ms 5718.75275
```

Counts match the builder report (1159 / 6800 / 37). The pytest wall time differs (401 s vs 397 s), as
expected on a rerun.

## 2. Falsification

Two exported copies at head `c92b45d7`:

- `/tmp/verify-9-20-falsify` — mutants.
- `/tmp/verify-9-20-base` — base `42232b30` for the design-check comparison.

Both copies were removed with `git worktree remove --force`; `git worktree list` no longer holds them. No
restore ran against the builder tree.

### Mutant A — push record guard

Edit: delete `self._write_push(request, worktree, sha)` at
`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:58` in the copy.

```text
FAILED .../test_push_own_branch_usecase.py::test_should_write_a_branch_pushed_record_when_a_push_succeeds
FAILED .../test_push_own_branch_usecase.py::test_should_write_no_second_record_when_the_same_request_id_is_pushed_again
FAILED .../test_push_own_branch_usecase.py::test_should_omit_story_id_when_a_shared_agent_pushes_its_own_branch
3 failed, 13 passed in 0.45s
ValueError: not enough values to unpack (expected 1, got 0)
```

### Mutant B — sleep guard

Edit: at `runtime/celestia/shared/domain/rules/obligations.py:411`, replace
`clock.awake_since(row.opened_at).total_seconds` with
`(clock.now() - row.opened_at).total_seconds()`.

```text
FAILED runtime/celestia/shared/domain/rules/test_obligations.py::test_should_not_count_sleep_toward_a_deadline
1 failed, 16 passed in 0.04s
```

### Probe — is that test the only guard?

With mutant B still in the copy, mark `test_should_not_count_sleep_toward_a_deadline` skipped:

```text
16 passed, 1 skipped in 0.03s
```

The whole `test_obligations.py` file goes green. That test alone catches the sleep defect; no other test in
the file covers it.

Both mutations are absent from the builder tree. `git status` shows no change to `runtime/`.

## 3. AC check

All 23 tests named by the spec's AC-to-test table (`spec-9-20…md:224-232`) exist at head and are
collected. Command per node id:
`pytest --collect-only -q <path>::<test>`. Every one answered exactly one collected item. No missing or
renamed test.

### AC 1 — 8 tests

| Test | file:line |
| --- | --- |
| `test_should_open_an_item_obligation_for_the_recipient_when_an_inbox_item_is_written` | `runtime/celestia/shared/domain/rules/test_obligations.py:116` |
| `test_should_settle_the_item_obligation_when_the_owner_acks_and_records_an_outcome` | `…/test_obligations.py:133` |
| `test_should_keep_the_item_obligation_open_when_the_owner_acks_and_records_nothing` | `…/test_obligations.py:148` |
| `test_should_settle_a_notice_item_on_its_ack_alone` | `…/test_obligations.py:160` |
| `test_should_give_the_validating_row_to_the_dm_when_every_result_is_in` | `…/test_obligations.py:172` |
| `test_should_open_a_building_row_when_a_pushed_head_has_no_result` | `…/test_obligations.py:194` |
| `test_should_skip_a_parked_row_when_an_escalation_names_the_story` | `…/test_obligations.py:247` |
| `test_should_derive_the_same_keys_and_deadlines_from_the_same_records` | `…/test_obligations.py:282` |

### AC 2 — 11 tests

| Test | file:line |
| --- | --- |
| `test_should_ring_again_when_a_row_is_overdue_and_below_the_cap` | `…/test_obligations.py:316` |
| `test_should_raise_health_once_when_the_rings_reach_the_cap` | `…/test_obligations.py:329` |
| `test_should_escalate_once_when_escalate_after_min_passed` | `…/test_obligations.py:352` |
| `test_should_not_count_sleep_toward_a_deadline` | `…/test_obligations.py:384` |
| `test_should_write_an_overdue_record_and_a_ring_item_for_each_rering` | `runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py:280` |
| `test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem` | `runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:1296` |
| `test_should_open_a_rescue_escalation_as_the_runner` | `…/test_sweep_obligations_usecase.py:306` |
| `test_should_write_nothing_twice_when_the_loop_replays` | `…/test_sweep_obligations_usecase.py:370` |
| `test_should_go_on_with_other_rows_when_one_ring_fails` | `…/test_sweep_obligations_usecase.py:388` |
| `test_should_register_the_sweep_in_the_loop_timer` | `runtime/celestia/modules/clocks/test_clocks_module.py:102` |
| `test_should_load_the_obligation_waits_when_timeouts_omits_them` | `runtime/celestia/shared/domain/entities/test_config.py:323` |

### AC 3 — 2 tests

| Test | file:line |
| --- | --- |
| `test_should_close_the_row_when_a_settling_record_comes_after_a_ring` | `…/test_obligations.py:397` |
| `test_should_write_no_ring_after_a_late_outcome` | `…/test_sweep_obligations_usecase.py:424` |

### AC 4 — 1 test

| Test | file:line |
| --- | --- |
| `test_should_make_every_owned_row_overdue_when_the_session_turn_ended_unsettled` | `…/test_obligations.py:421` |

### AC 5 — 1 test

| Test | file:line |
| --- | --- |
| `test_should_ring_the_dm_when_todo_cli_1_passed_at_d049ace_and_the_dm_recorded_no_outcome` | `…/test_sweep_obligations_usecase.py:252` |

### Spot checks (test body read, not name only)

- **AC 1, building row.** `test_should_open_a_building_row_when_a_pushed_head_has_no_result`
  (`test_obligations.py:194`) seeds `_push(STORY, SHA, …)` in `pushes.jsonl` with no result and asserts
  `run:<story>:building:<push id>`, owner `lab-1-dev`, deadline `NOW + 8 min` (10 minus the 2-minute push
  age). Code: `_building_rows` at `obligations.py:342`. Supersession and the has-result case have their own
  tests at `:215` and `:232`.
- **AC 2, R10 replay.** `test_should_ring_the_dm_when_todo_cli_1…` (`test_sweep_obligations_usecase.py:252`)
  seeds the R10 state log ending at `2026-12-06T02:40:23.658Z`, a holdout at `02:40:45`, the Validator's
  message and the DM's ack; clock awake 10 min 36 s; it asserts one `rering`, owner `delivery-manager`,
  `deadline == "2026-12-06T02:50:45Z"` (holdout + `review_wait_min` 10) and one DM item. Code:
  `_validating_owner` at `obligations.py:269`.
- **AC 3, late outcome.** `test_should_write_no_ring_after_a_late_outcome`
  (`test_sweep_obligations_usecase.py:424`) adds a `reviewing` move two minutes ago, runs two sweeps, and
  asserts no `obligation.overdue` for the validating key. `test_should_close_the_row_when_a_settling_record_comes_after_a_ring`
  (`test_obligations.py:397`) asserts `(rows, actions) == ((), ())` after a ring and a later outcome.
- **AC 4, unsettled turn.** `test_should_make_every_owned_row_overdue_when_the_session_turn_ended_unsettled`
  (`test_obligations.py:421`) asserts `row.deadline == turn time` and one `rering`. Code:
  `_with_unsettled_turns` at `obligations.py:385` reads `turns.jsonl`, `next == "unsettled"`, and sets the
  deadline of each row the named owner holds.
- **AC 5, R10 fixture.** `_r10_seed` (`test_sweep_obligations_usecase.py:157`) is hand-built, not loaded
  from the run folder. Its `validating` move time `02:40:23.658Z` matches
  `tests/uat/run/2026-12-06-03/evidence/final/runs/todo-cli.1.state.jsonl`; `02:40:45` is the documented
  holdout pass and does not appear in the copied evidence files. The spec asks to "build a fixture from" the
  evidence, so this is within the plan. The replay asserts the DM ring and `02:50:45Z` deadline.

### Supporting tests (not counted in the 23)

Present and green in the full run: supersession (`:215`), no-row-with-result (`:232`), refusal cap
(`:301`), the three `test_dispatch_refusals.py` tests, the two `test_dispatch_story_handler.py` tests, and
`test_should_not_ring_a_claimed_row_when_a_restart_cleared_its_refusal_count`
(`test_sweep_obligations_usecase.py:445`).

## 4. Design checks

Run from
`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/`.

### `validate_json.py 02-factory-records .`

```text
ok branch.pushed.examples.json 1
FAIL obligation.overdue.examples.json[0] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL obligation.overdue.examples.json[0] []: Unevaluated properties are not allowed ('action', 'attempt', 'deadline', 'obligation', 'opened_by', 'owner', 'story_id' were unexpected)
FAIL turn.ended.examples.json[0] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL turn.ended.examples.json[0] []: Unevaluated properties are not allowed ('agent_id', 'next', 'reason', 'session_id' were unexpected)
FAIL turn.ended.examples.json[1] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL turn.ended.examples.json[1] []: Unevaluated properties are not allowed ('agent_id', 'blocks', 'next', 'reason', 'session_id' were unexpected)
BAD 6
```

No failure names `branch.pushed` or `pushes.jsonl`.

### Pre-existing check at base `42232b30`

Same command in `/tmp/verify-9-20-base` produced the **same six** `FAIL` lines and `BAD 6`. At base there is
no `branch.pushed` example to pass. Verdict: pre-existing, not a 9.20 defect. Not fixed.

### `tools/check_records_negative.py`

```text
negative cases 492, wrongly accepted 0
```

### Schema copies and kind count

```text
identical branch.pushed.schema.json cd3b233312593bbb…
identical P_BRANCH_PUSHED.schema.json e648ded97cfe19e4…
catalog len 44
test_schemas.py: 92 passed
```

`cmp` is byte-identical between `designs/02-factory-records/` and
`runtime/celestia/shared/files/repositories/schemas/02-factory-records/`. `_catalog.json` holds 44 entries.
`test_schemas.py:66` asserts 44 and passes.

## 5. UAT preparation — TC-9.20-01

Read the case. It targets this head, with the gaps below.

### `[timeouts]` keys the case lowers

All four exist in `TimeoutSettings` (`runtime/celestia/shared/domain/entities/config.py:39,40,46,47`):
`review_wait_min=10`, `item_outcome_wait_min=10`, `rering_cap=2`, `escalate_after_min=30`. They also exist
in `runtime/celestia/shared/config/schemas/factory-config.schema.json` under `timeouts` (`:131,146,166,171`).
`load_config.py:241` builds `TimeoutSettings(**settings.get("timeouts", {}))`, so a partial table keeps the
defaults. The case's file path `$PRODUCT_ROOT/.factory-runtime/config/factory.toml` is the one the CLI reads:
`RUNTIME = Path(__file__).resolve().parents[2]` (`cli_app.py:19`) and `config_directory = RUNTIME / "config"`
(`cli_app.py:538`). The default `runtime/config/factory.toml` has no `[timeouts]` table today, so the append
works unless the scratch product added one; the case already says to edit in that case.

### Records and paths the case reads

| Case read | Written by | Match |
| --- | --- | --- |
| `$FACTORY/obligations.jsonl` (`obligation`, `owner`, `deadline`, `action`, `attempt`, `story_id`) | `sweep_obligations_usecase.py:130-141` | Yes; catalog path `obligations.jsonl` (`record_catalog.py:153`) |
| `$FACTORY/health.jsonl` `problems[].check == "obligation-overdue"`, `subject` | digest `digest_record`, `P_HEALTH.schema.json:35`; sweep `_maintain_health` (`:172`) and `obligation_problems` (`obligations.py:97`) | Yes; subject is the obligation key |
| `$FACTORY/agents/operations-director/inbox.jsonl` item `health` | `digest_items` with `to_operations` (`health_digest.py`), key `runner:obligation:<key>:health-item:<digest id>`, `ref` = digest id | Yes for a DM-owned row |
| `$FACTORY/escalations.jsonl` `kind == "escalation.opened"`, `story_id`, `issue` | `open_escalation_usecase.py:64-80`, `opened_record` (`escalation.py:140`) | Yes; `story_id` is only present when the row names one (it does here) |
| `$FACTORY/runs/$STORY/state.jsonl`, `holdouts.jsonl` | run state moves and `holdout.result` | Yes |
| `$FACTORY/agents/delivery-manager/turns.jsonl` | 9.19 (not built); sweep reads it at `AGENT_TURNS` (`sweep_obligations_usecase.py:34`) | Yes for the seeded fallback |
| `$FACTORY_HOME/registry/sessions.json` `.sessions[].agent_id/display_name/session_id` | `JsonRegistryRepository` | Yes (`registry-sessions.example.json` shape) |
| `$FACTORY_HOME/claude/projects/...` transcript | `FactoryHome.claude` | Yes |
| `$FACTORY_HOME/gate/state/.factory` | `FactoryHome.state_worktree / ".factory"` (`factory_home.py:151-155`) | Yes |
| `$FACTORY_HOME/bin/celestia` | `FactoryHome.bin` | Yes (present in the guest) |

Scenario 1's expected order — `rering` 1, `rering` 2, `health`, `escalation` — matches
`overdue_actions` (`obligations.py:78-95`): rings while below `rering_cap`, one `health` at the cap, and
`escalation` once awake time past the deadline reaches `escalate_after_min`. Rings are one loop apart
(`_ring_spaced`, `obligations.py:425`). With `review_wait_min=2` and `escalate_after_min=6`, the escalation
lands about 8 minutes after the holdout. The DM-owned row routes its health item to the Operations Director
(`addressed_to_operations`, `obligations.py:118`). Killing the DM pane does not relaunch the session: the
wake handler answers `no session to wake` (`wake_agent_handler.py:92-95`), and the ring writes its item
before the wake. The premise of scenario 1 holds.

### Scenario 4 "without 9.19, seed a turn.ended line"

Valid at this head.

- No code writes `turn.ended`; only `obligations.py:385` reads it, and 9.19 is `ready-for-dev` in
  `sprint-status.yaml:162`.
- The seeded line carries the envelope and every required `P_TURN_ENDED` field (`agent`, `kind`,
  `request_id`, `agent_id`, `session_id`, `next`) plus optional `reason` and `blocks`.
- The seeded `id` is a UUIDv4 and the schema asks UUIDv7, but the JSONL reader does not validate on read:
  `_read_records` only parses JSON (`jsonl_record_repository.py:220-229`), and the sweep swallows a failed
  log read (`sweep_obligations_usecase.py:227-232`). The record is read and honoured.
- The sweep compares against the row owner, so `agent_id: "delivery-manager"` (not the session id) is
  correct; the case sets exactly that.

### Case fixes applied

1. **Scenario 3 now has a Given.** It uses `$STORY3`, last in plan order, waits for that Story's
   `validating` move and its **first** `rering`, asserts `COUNT == 1` and no `health`/`escalation` before
   the stop, then stops and starts and waits for `attempt > $BEFORE`. A key that is not fresh writes
   `s3-not-run.txt` and the attempt is NOT RUN instead of a timed-out false FAIL.
2. **Scenario 4's item is explicit and created by the case.** The operator kills the DM pane, appends one
   `inbox.item` (`item: message`) with a generated id, and proves `acked=0`, `overdue=0` and an item
   deadline still in the future before seeding `turn.ended`. The seeded fallback stays for the pre-9.19
   build; the case says to rerun after 9.19.
3. **Preconditions now hold three Stories** (`$STORY`, `$STORY2`, `$STORY3`) at `ready-for-dev`, `$STORY3`
   last in plan order, with the variables exported in the block.
4. **Scenario 2 now restarts the court** explicitly, so the DM pane killed in scenario 1 returns; it waits
   for the pane before typing.
5. **Preconditions create the run folder** (`mkdir -p "$RUN_DIR/evidence"`) and name
   `tests/uat/run/2026-12-07-01`.
6. The variables line with an apostrophe inside `${RUN_DIR:?…}` was reworded: macOS `bash` 3.2 refuses to
   parse it, while zsh accepts it. All six `bash` blocks now pass `bash -n` and `zsh -n`.

No product edit was needed.

### Tools the case needs

| Tool | Exists | Where |
| --- | --- | --- |
| `tart-box` | Yes | host `~/bin/tart-box`; `factory-lab` is off now |
| `gh` | Yes | guest `/opt/homebrew/bin/gh` 2.103.3 |
| `jq` | Yes | guest `/usr/bin/jq` |
| `tmux` | Yes | guest `/opt/homebrew/bin/tmux` 3.7c; `-L celestia` is the court's server |
| `wait_until.sh` | Yes | guest `/Users/admin/celestia-factory/tests/uat/harness/wait_until.sh`, executable |
| `uv` / `node` / `claude` | Yes | `uv` 0.12.22, `node` 26.10.0, `claude` 2.1.308 |
| `sudo launchctl asuser 501` | Used by earlier cases | guest GUI session; `$GUI_UID=501` |

Caveat measured on the guest: a non-interactive SSH shell has no Homebrew on `PATH`, so `gh`, `tmux`, `uv`
and `node` answer "missing" unless the command uses a login shell or an absolute path. The case's
`$CELESTIA` is absolute; its `start` step already wraps `zsh -lc`.

### VM setup and run folder

- `tart-box start` is enough: the case settles every assertion from files, tmux and the CLI. No visible
  screen, so no `gui` and no `cua-vm` step. A TCC or keychain dialog is the only reason to switch to
  `tart-box gui`.
- Sync the host tree to `/Users/admin/celestia-factory` with the AGENTS.md rsync, excluding `tests/uat/run`
  so a previous run is not deleted.
- Deploy head runtime to `$PRODUCT_ROOT/.factory-runtime`: copy `celestia/` and `VERSION` only, with
  `--exclude __pycache__ --exclude '*.pyc'`; do not copy `runtime/config/`. Commit and push to `origin/main`
  so the precondition on `.factory-runtime/VERSION` holds, then restart the court in the GUI session.
- Variables: `PROJECT_ROOT=/Users/admin/celestia-factory`,
  `PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test`,
  `FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test`, `GUI_UID=501`, `STORY`,
  `STORY2` (and a third Story if scenario 3 is fixed that way), `PRODUCT_REPO`, and
  `RUN_DIR=$PROJECT_ROOT/tests/uat/run/2026-12-07-01`. `tests/uat/run/` has no `2026-12-07-*` folder yet,
  so `2026-12-07-01` is the next free run folder. Create `$RUN_DIR/evidence/`.
- The run folder lives only in the guest: copy it to the host before any host-to-guest sync, and stop the
  VM with `tart-box stop` before the result is written.

### UAT readiness decision

**READY.** The case was patched in this session: scenario 3 owns a fresh `$STORY3` key and asserts it; scenario
4 creates its own DM item and proves it open before the seed; preconditions hold three Stories and create the
run folder. All six shell blocks pass `bash -n` and `zsh -n`. The run folder is
`tests/uat/run/2026-12-07-01`. The seeded `turn.ended` path is the one to run while 9.19 is not built. No
product edit was needed.

## 6. Verdict

Implementation: **PASS**.

- Four gates pass with the builder's counts.
- All 23 AC-named tests exist, are collected, and are green in the full run; the five AC spot checks carry
  real assertions.
- Both falsification mutants turn the expected test red; the sleep test is the sole guard for that defect.
- `branch.pushed` validates; the shipped schemas are byte-identical; the catalog holds 44 kinds;
  `check_records_negative.py` passes. The six `validate_json.py` failures reproduce identically at base
  `42232b30`, so they are pre-existing and outside 9.20.

Story close: UAT is **READY**. Dispatch TC-9.20-01 on `factory-lab` with the fixture named above. The Story
code itself needs no change.

Nothing is left running: the VM is off and both verifier worktrees are removed. No product file was changed
by this verifier; the concurrent uncommitted `runtime/` changes noted at the top belong to another session
and must be resolved before the UAT deploy.
