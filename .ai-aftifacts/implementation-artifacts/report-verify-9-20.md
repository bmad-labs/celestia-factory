# Verifier report — Story 9.20

Round 2. Branch `feat/epic-9-reliability`. Base `42232b30`; round-1 head `c92b45d7`; fix code
`1ad96b30fcd38276a1fa47cf60d65ac88c88d082`; docs head `e1ea50a4c732dd894e6c82ac603a9aa6d32770f9`.

Triage `triage-9-20-r1.md`, builder fix report `report-builder-9-20-fix1.md`.

No product code, design file or Story spec was edited by this verifier. The two dirty submodule pointers
under `tests/uat/run/2026-11-10-01/` were already there.

## 1. Gates

Run once from the repository root at `e1ea50a4`.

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
6823 passed in 403.52s (0:06:43)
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
duration_ms 10031.464041
```

Counts match the builder (`1159` / `6823` / `37`). Test count rose from `6800` at `c92b45d7` by 23.

## 2. Triage rows R1-1 … R1-30

Every named test exists and is collected. `pytest --collect-only -q` answers one item per node id.

| Row | State | Evidence at head | Verdict |
| --- | --- | --- | --- |
| R1-1 | Fixed | `obligations.py:190` `_runner_reminder` skips obligation- and health-item-prefixed ids and runner `notice`/`health` items. Tests `test_obligations.py:480`, `test_sweep_obligations_usecase.py:522`. | **Gap:** the bounded-ring test does not redden under the required mutant (section 3). |
| R1-2 | Fixed | `health_digest.py:457` `request_key`: readable id at ≤128, else `sha256(key)[:16]`; used at `health_digest.py:452` and `sweep_obligations_usecase.py:119,132,148`. Test `test_run_health_digest_usecase.py:1344`; mutant red. | Pass |
| R1-3 | Fixed | `sweep_obligations_usecase.py:147-180` checks `ESCALATIONS` by request key, opens first, writes the marker last. Test `test_sweep_obligations_usecase.py:550` asserts no marker after the throw, one after retry, two bus calls. | Pass |
| R1-4 | Fixed | `obligations.py:88-107` escalates only at `rings >= cap`, health done, and `escalate_after_min`; `attempt = len(rings)`. Test `test_obligations.py:505` asserts `(1,2,2,2)`. | Pass |
| R1-5 | Fixed | `push_own_branch_usecase.py:56` reads `refs/heads/<branch>`. Test `test_push_own_branch_usecase.py:336` sets HEAD to another ref and asserts `c9` in the presenter and record. | Pass |
| R1-6 | Fixed | `push_own_branch_usecase.py:59-79` catches the append fault and logs branch and SHA. Tests `:355` (OSError, asserts `succeeded` + SHA) and `:376` (CF104, asserts `new request_id`). | Pass |
| R1-7 | Fixed | `test_sweep_obligations_usecase.py:385` removes the first record, advances 60 s, asserts one item and one record. Removing the guard would write the item twice. | Pass |
| R1-8 | Fixed | `test_obligations.py:405` asserts the settled row and no action; `test_sweep_obligations_usecase.py:442` seeds one ring, appends the `reviewing` move, runs two loops and asserts the record list is still the one ring. | Pass |
| R1-9 | Fixed | `test_config.py:324` loads a real config directory via `load_config`, twice, and asserts all nine waits `(10,10,10,3,30,10,30,2,30)` and the partial `(4,…)`. | Pass |
| R1-10 | Fixed | `sweep_obligations_usecase.py` `_display_name`; test `:612` asserts `Domain Keeper` in the ring summary and the escalation question. | Pass |
| R1-11 | Fixed | `obligations.py:227` `owner_of` prefers `agent_id`. Test `test_obligations.py:537` uses a runner `turn.ended` with `agent_id` the owner and asserts the row settles. | Pass |
| R1-12 | Fixed | Test `test_obligations.py:571` asserts no validating row and `names no Lab` in the log. The behaviour is inherently an absence; the log assertion is the positive half. | Pass |
| R1-13 | Fixed | `Obligation.settled_by` set from `SETTLED_BY`; test `test_obligations.py:644` compares the map for all seven row kinds to `SETTLED_BY`. | Pass |
| R1-14 | Fixed in code | `obligations.py:412` logs the Story id. The R1-15 test asserts only `no run state`, not the Story id. | Pass with weak assertion |
| R1-15 | Fixed | `obligations.py:389-443`: state gate `claimed`/`building`, deadline `max(push, newest move) + wait`, fallback owner `push.agent` with a warning. Tests `test_obligations.py:596` (merged move → no row) and `:615` (no state log → row owned by push agent, warning). | Pass |
| R1-16 | Fixed | Three design files only: `_catalog.json:1364`, `branch.pushed.md:8`, `README.md:38` now read "the caller's bound id, appended by the runner for its `celestia push`". Renderer rerun on a clean export produced no diff. | Pass |
| R1-17 | Fixed | `run_health_digest_usecase.py:374-384` treats only the DM inbox fault as "all held". Test `:1432` breaks the OD inbox and asserts the DM item is written and woken. | Pass |
| R1-18 | Fixed | Test `test_obligations.py:555` puts ack and outcome at one time and asserts the row settles (`>=`). | Pass |
| R1-19 | Fixed | `obligations.py:567-574` treats a naive time as UTC. Test `test_sweep_obligations_usecase.py:660` has one naive row and one good row and asserts the good row is swept. | Pass |
| R1-20 | Fixed | `dispatch_story_handler.py:41-43` counts a refusal when `answer is None or not dispatched`. Test `:97` asserts the count for `dispatched=False`; the clear case has its own test. | Pass |
| R1-21 | Fixed | `archive_stale_health_usecase.py:42-44` skips the obligation prefix. Test `test_archive_stale_health_usecase.py:124` keeps a 25-hour obligation problem and writes no archive line. | Pass |
| R1-22 | Fixed | Test `test_sweep_obligations_usecase.py:644` asserts `Review the plan` in the ring summary. | Pass |
| R1-23 | Fixed | Test `test_obligations.py:629` pushes with no `story_id` and asserts no building row. Mutant fallback to the run Story id opens one. | Pass |
| R1-24 | Fixed | Test `test_run_health_digest_usecase.py:1296` asserts both inboxes: DM summary carries only `stale-claim`, OD summary carries only the key, both `ref` the digest. | Pass |
| R1-25 | Fixed | Test `test_obligations.py:446` has two owned rows and one foreign row; only the owned deadlines move and only they become actions. | Pass |
| R1-26 | Fixed | Test `test_sweep_obligations_usecase.py:683` asserts one deadline across `rering`, `rering`, `health`, `escalation`. | Pass |
| R1-27 | Fixed | Test `:486` asserts the positive ring first, then the cleared count writes no new record. | Pass |
| R1-28 | Fixed | Test `test_obligations.py:289` asserts `first` before `first == second`. | Pass |
| R1-29 | Fixed | Test `test_run_health_digest_usecase.py:1380` seeds an unacked OD item and asserts the OD inbox is unchanged after the next digest. | Pass |
| R1-30 | Doc only | `test_sweep_obligations_usecase.py:168-173` names the evidence path and `tests/uat/run/2026-12-06-03/log.md:28`. | Pass |

### Spot checks in code

- **R1-1 reminder skip.** `_runner_reminder` (`obligations.py:190-194`) returns True for
  `request_id.startswith(OBLIGATION_KEY)`, `request_id.startswith("runner:health-item:")`, and
  `agent == runner` with `item in (notice, health)`. `_item_rows` calls it at `:164` before opening a row.
- **R1-2 request key.** `request_key` (`health_digest.py:457-467`) returns the readable id when
  `len <= 128`, else `runner:obligation:<sha256(key)[:16]>:<suffix>`. The full key stays in the
  `obligation` field; all four writers use the helper.
- **R1-3 escalation retry.** `_escalate` (`sweep_obligations_usecase.py:147`) checks
  `find_by_request_id(ESCALATIONS, request_id)` before `bus.execute`, and `_write_overdue` runs after the
  open, so a thrown open writes no marker. The outer per-row catch (`:100-104`) keeps the loop alive.
- **R1-15 building gate.** `_building_rows` (`obligations.py:389-443`) skips a state whose newest move is
  not `claimed`/`building`, uses `max(push.time, newest move)` as `opened_at`, and falls back to the push
  agent with a warning when the state log or `lab_id` is absent.
- **R1-21 TTL skip.** `ArchiveStaleHealthUseCase.execute` (`archive_stale_health_usecase.py:36-47`) skips
  every key with the obligation prefix (`:41`) before the stale test; the sweep owns that lifetime.

## 3. Falsification

Copy `/tmp/verify-9-20-r2` at `e1ea50a4`, removed after the probes. No mutant is in the builder tree.

### Mutant A — reminder skip removed

Edit: `_runner_reminder` returns `False`.

Required test (triage R1-1), `test_should_ring_an_unacked_item_only_rering_cap_times`:

```text
1 passed in 0.23s
```

**Not red.** The rule twin `test_should_open_no_row_for_a_runner_reminder_item` does go red:

```text
FAILED runtime/celestia/shared/domain/rules/test_obligations.py::test_should_open_no_row_for_a_runner_reminder_item
assert rows == ()
```

Cause: the sweep test builds `TimeoutSettings(escalate_after_min=1)` and leaves `item_outcome_wait_min` at
10. It runs four 60 s loops, so a row opened by a ring notice cannot reach its 10-minute deadline inside the
test; the missing skip is invisible. Fix: build the test target with
`TimeoutSettings(item_outcome_wait_min=1, escalate_after_min=1)` and run a fifth loop. The rule test already
kills the mutant, but the triage names the bounded-ring test as the regression. Checked in a second export
`/tmp/verify-9-20-r2b`: with that one settings change, the same mutant reddens the test (`1 failed`,
assertion at `test_sweep_obligations_usecase.py:540`). The copy is removed.

### Mutant B — 128-char guard removed

Edit: `request_key` returns the readable id without the length check.

```text
FAILED runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py::test_should_keep_the_health_item_request_id_within_128_characters_for_a_long_obligation_key
AssertionError: assert 158 <= 128
```

Red as claimed, `158` characters for the 70-character Story id.

### Builder mutant claims

`R1-2` red (reproduced), `R1-1` not covered by the named sweep test (above). The other two builder mutants
are plausible from the code: removing the R1-4 gate emits `escalation` on the first loop with `attempt 0`;
routing every problem to the DM at R1-24 puts the obligation key in the DM summary, which the test forbids.

## 4. AC tests

All 23 tests named by the spec's AC-to-test table are still present at `e1ea50a4` and collect:

```text
collected: 23 / 23
```

Line numbers moved with the added tests; the node ids are unchanged, for example
`test_obligations.py:123` (item row), `:201` (building row), `:289` (restart), `:392` (sleep),
`:446` (unsettled turn); `test_sweep_obligations_usecase.py:267` (R10 replay), `:385` (replay),
`:442` (late outcome); `test_run_health_digest_usecase.py:1296` (OD item); `test_config.py:324`;
`test_clocks_module.py:102`.

## 5. Design checks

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

The same six failures reproduce at base `42232b30`; `branch.pushed` passes. Unchanged.

### `tools/check_records_negative.py`

```text
negative cases 492, wrongly accepted 0
```

### Design changes and copies

Only R1-16 changed, in three files: `_catalog.json`, `branch.pushed.md`, `README.md`. The catalog writer
now reads "the caller's bound id, appended by the runner for its `celestia push`", matching
`Record.create(request.agent_id, …)`. No schema, payload, API or canon row changed.

`branch.pushed.schema.json` and `P_BRANCH_PUSHED.schema.json` remain byte-identical between the design
folder and the shipped copy. The catalog holds 44 kinds. Re-running `render_records.py` in a clean export of
`e1ea50a4` changed no file.

## 6. UAT

`tests/uat/testcases/TC-9.20-01-every-obligation-has-an-owner-and-a-deadline.md` is committed at
`e1ea50a4`. It is runnable at this head.

- **Scenario 3 has a deterministic Given.** It owns `$STORY3`, last in plan order, waits its `validating`
  move and first `rering`, asserts `COUNT == 1` and no `health`/`escalation` in
  `evidence/s3-before.txt`, then stops/starts and waits for `attempt > $BEFORE`. A key that is not fresh
  writes `s3-not-run.txt`.
- **Scenario 4 has a deterministic Given.** The case kills the DM pane, appends one `inbox.item`
  (`item: message`, generated id), proves `acked=0`, `overdue=0` and the item deadline still in the future,
  then seeds `turn.ended next: unsettled` and asserts one `rering` whose `deadline` is the turn time. The
  seeded fallback is documented for the pre-9.19 build, with the rerun after 9.19 and cleanup of both
  seeded lines.
- **Preconditions hold three Stories** (`$STORY`, `$STORY2`, `$STORY3`) and create
  `tests/uat/run/2026-12-07-01/evidence`.
- **Commands parse.** Six `bash` blocks; all pass `bash -n` and `zsh -n`. Every `Given`/`When`/`Then`/`And`
  line ends with two spaces.

### Court fixture the UAT Runner needs

- VM `factory-lab` via `tart-box start`; Factory source `/Users/admin/celestia-factory` at this head;
  scratch product `/Users/admin/uat/celestia-factory-test`; Factory home
  `/Users/admin/.celestia/bmad-labs-celestia-factory-test`; `GUI_UID=501`.
- The scratch product's `origin/main` holds the head runtime: copy `celestia/` and `VERSION` into
  `.factory-runtime/` (exclude `__pycache__` and `*.pyc`, do not copy `config/`), commit and push.
- Plan: three feature Stories at `ready-for-dev` — `$STORY`, `$STORY2`, `$STORY3` last — each a small
  build; no other Story in flight.
- `factory.toml` `[timeouts]`: `review_wait_min = 2`, `item_outcome_wait_min = 2`, `rering_cap = 2`,
  `escalate_after_min = 6`; save the old file, commit and push, then start the court once in the GUI
  session (`sudo launchctl asuser 501 sudo -u admin zsh -lc '… celestia start .ai-aftifacts/planning-artifacts'`).
- Run folder `tests/uat/run/2026-12-07-01/` with `evidence/`. Scenarios run 1 → 2 → 3 → 4; scenario 2
  restarts the court to restore the killed DM pane, scenario 3 restarts it again.
- Tools measured in the guest: `gh` 2.103.3, `jq`, `tmux` 3.7c, `wait_until.sh`, `uv`, `node`,
  `claude` 2.1.308. A non-interactive SSH shell lacks Homebrew on `PATH`; use a login shell or absolute
  paths.

The UAT itself is not run here; the leader dispatches the UAT Runner.

## 7. Verdict

**FAIL — one test fix, no product change.**

- Four gates pass with the builder's counts.
- All 30 triage rows are fixed in code; every named test exists, collects and asserts the fixed behaviour.
- The required falsification of R1-1 fails: with the reminder skip removed,
  `test_should_ring_an_unacked_item_only_rering_cap_times` stays green because it leaves
  `item_outcome_wait_min` at 10 and runs four minutes. The rule test
  `test_should_open_no_row_for_a_runner_reminder_item` does kill the mutant.
- Required fix: build that sweep target with `item_outcome_wait_min=1` (and run a fifth loop) so it can see
  a reminder row's deadline; then the mutant reddens. No product file changes.
- Minor: R1-14's warning names the Story, but its covering test asserts only `no run state`.
- R1-16 is the only design change and the renders are clean; the six `validate_json` failures and the
  492-case negative check are unchanged.
- UAT case is ready; dispatch after the R1-1 test fix.

Nothing this verifier started is left running; the probe worktree and the render export are removed. The
UAT Runner has `factory-lab` up for the live case.
