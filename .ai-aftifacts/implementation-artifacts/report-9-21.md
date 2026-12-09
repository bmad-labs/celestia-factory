# Story 9.21 build report

Status: `in-review`. Commit `6485271c` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`,
cut from `feat/epic-9-reliability` at `37b5ebaf`. No merge, no push. UAT NOT RUN.

## What changed

| Area | File | Change |
| --- | --- | --- |
| Config | `shared/domain/entities/config.py` | `claim_wait_min = 10`, `plan_wait_min = 15`; `dispatch_refusal_loops` stays with a comment (Q1) |
| Config test | `shared/domain/entities/test_config.py`, `shared/config/test_load_config.py` | both defaults and a `[timeouts]` read |
| Claimed deadline | `shared/domain/rules/obligations.py`, `shared/domain/entities/obligation.py` | `deadline: datetime`; `claim_wait_min`; `_action_deadline` deleted |
| Refusal counter | `shared/common/utils/dispatch_refusals.py` + test | deleted; class, parameter and wiring gone |
| Park | `modules/delivery/usecases/dispatch_story_usecase.py`, `modules/delivery/models/dispatch_held.py`, `dispatch_story_handler.py`, `dispatch_presenter.py`, `modules/story/usecases/set_run_state_usecase.py`, `shared/domain/entities/run.py` | `DispatchHeld` (`CF602`); presenter `refused`; runner writes `claimed → parked`, DM notice, wake, each keyed |
| Spec folder | `shared/domain/rules/story_spec.py`, `modules/delivery/usecases/read_build_result_usecase.py` | `spec_folder_hint` returns a real folder, never a glob |
| Sync answer | `modules/delivery/usecases/execute_request_usecase.py` | names both heads; `_refresh_plan_tree` sends `SyncStagingCommand` after a Plan merge and on the already-merged replay |
| `plan:` row | `shared/domain/rules/obligations.py`, `modules/clocks/usecases/sweep_obligations_usecase.py`, `shared/files/repositories/obligation_logs.py`, `apps/runner_app.py` | row owner `po`, `plan_wait_min`, opens at the newest PO `session.started`; `ls_tree` presence read |
| Item settle | `shared/domain/rules/obligations.py` | owner's `Session.last_outcome_at` at or after the ack closes the row |
| Tests | 12 files | red first, then green; `test_dispatch_refusals.py` deleted |

Footprint: 15 product files (1 new `dispatch_held.py`, 2 deleted) and 12 test files; no design or schema
file.

## Acceptance criteria

| AC | Test | Result |
| --- | --- | --- |
| 1 | `test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00`; `test_should_build_the_same_claimed_deadline_when_the_records_are_read_twice`; `test_should_ring_the_dm_when_a_claimed_row_passes_claim_wait_min`; `test_should_read_claim_wait_min_and_plan_wait_min_when_timeouts_set_them` | PASS |
| 2 | `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live`; `test_should_not_park_when_the_storys_own_dev_is_live`; `test_should_write_one_park_when_the_claim_is_replayed`; `test_should_not_park_when_the_dispatch_answers_a_done_spec`; `test_should_return_the_refusal_naming_the_holder_when_the_dispatch_answers_cf602`; `test_should_allow_the_runner_to_park_a_claimed_run` | PASS |
| 3 | `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3`; `test_should_name_the_spec_folder_when_a_missing_spec_is_named` | PASS |
| 4 | `test_should_name_main_and_staging_heads_when_sync_staging_answers`; `test_should_refresh_the_plan_tree_when_a_plan_pr_merges`; `test_should_send_no_plan_tree_refresh_when_the_merge_is_refused`; updated sync replay test | PASS |
| 5 | `test_should_open_a_plan_row_for_the_po_when_no_plan_exists_and_no_plan_branch_was_pushed`; `test_should_settle_the_plan_row_when_a_plan_branch_is_pushed`; `test_should_settle_the_plan_row_when_a_split_decision_is_recorded`; `test_should_open_no_plan_row_when_the_plan_is_present`; `test_should_open_no_plan_row_when_no_po_session_started`; `test_should_open_the_plan_row_when_the_staging_tree_holds_no_plan`; `test_should_count_the_plan_as_present_when_the_tree_holds_the_file`; `test_should_count_the_plan_as_present_when_the_git_read_fails` | PASS |
| 6 | `test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack`; `test_should_keep_an_item_open_when_the_outcome_mark_is_before_the_ack` | PASS |

## Red → green evidence

**Claimed deadline (AC 1).** Before the code, the rule and config tests were red:

```
FAILED runtime/celestia/shared/domain/rules/test_obligations.py::test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00
FAILED runtime/celestia/shared/domain/entities/test_config.py::test_should_load_the_obligation_waits_when_timeouts_omits_them
E   AttributeError: 'TimeoutSettings' object has no attribute 'claim_wait_min'
40 failed, 137 passed
```

After the code the same file is green, and the full suite passes.

**Park (AC 2).** `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live` was written
first. With the `_dispatch` park call disabled, it fails:

```
E   ValueError: not enough values to unpack (expected 2, got 1)
FAILED runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py::test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live
```

With the code restored: `1 passed in 0.28s`. The mutation was reverted before the final gates.

**Spec folder (AC 3).** Red was an `ImportError: cannot import name 'spec_folder_hint'` at collection;
the old assertion pinned the glob `spec-4-5-*.md`.

**Sync answer and tree (AC 4).** Red showed `main and staging agree at 91e57ec46aa0` where the test
wanted `main at 91e57ec46aa0, staging at 9cd3e97c45a7`, and the refresh test found no file at
`gate/merge`.

## Gates (AGENTS.md section 9, in order)

On the committed tree `6485271c`:

1. `ruff format --check` — `1181 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7239 passed in 586.79s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

## Deviations and decisions

- **`DispatchHeld` lives in `models/dispatch_held.py`, not above the use case.** The handler is imported
  by `delivery/commands/__init__.py`, so a runtime import from the use case in the handler is a cycle
  (`ImportError` at collection). The class is the same `CF602` subclass the plan named.
- **`open_obligations` gained `repo: str = ""`** beside `plan_present`, because the pure rule builds the
  key `plan:<repo>` and has no other source for the slug. Only the sweep passes it; the hook leaves the
  default and never opens a plan row.
- **Plan test name typo.** The plan's `test_should_count_the_plan_as_absent_when_the_tree_holds_the_file`
  describes a present plan; the positive test is `…count_the_plan_as_present…`.
- **`CANON_MOVES` keeps both writers** for `claimed → parked` (`delivery-manager`, `runner`). Task 4 said
  "add `RUNNER`", and the DM still parks a claimed Story at an open Escalation.
- **Seven contradictions followed as written:** the park's ring is written by `SetRunStateUseCase`; the
  park keys on `refused`; plan presence uses `ls_tree`; `decisions` and `session.started` are read every
  loop; `_action_deadline` is deleted; the refusal count has one reader and is gone.
- **Q1/Q3/Q4 decisions applied:** `dispatch_refusal_loops` kept; `SyncStagingCommand` reused;
  `P_BUILD_RESULT.spec_path` not edited.

## Contract check

- **No routing (AD-26).** The park records a fact and rings the DM; the DM decides. The `plan:` ring is a
  reminder; the PO decides.
- **No new record kind.** Only `run.state-changed`, `inbox.item` and `obligation.overdue` are written.
- **No new error code.** `DispatchHeld` carries `CF602`.
- **No new config key** beyond the two the design already names.
- **Layers (D18).** `obligations.py` and `story_spec.py` stay pure; git and the registry are read in the
  sweep; the plan-tree refresh is a `delivery` command on the bus; `story` reads the dispatch answer
  duck-typed, as `reconcile_runs_usecase.py:113` does.

## Open questions and deferred work

- `configuration.md:102` (`dispatch refusal loops`) and `obligations.md:96` are stale after A4. Q1 sends
  them to the epic-close correct-course proposal; no design file was edited here.
- `P_BUILD_RESULT.schema.json` still has no `spec_path` description (Q4). Report only.
- `deferred-work.md` (spec-4-2): the *after a Plan merge* half is closed; the *fresh gate with no
  `merge/` worktree* half stays open.
- UAT `TC-9.21-01` was NOT RUN. The harness needs the live court on `factory-lab`; this build did not
  start the VM.

## Round 2

Head `2f14f683` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`, after `85113efd`
(the previous builder's tests), `294af895`, `60e6304b` and `2f14f683`. No merge, no push. The triage
rows come from `triage-9-21-r1.md`.

Round-2 footprint: 7 product files, one new (`shared/domain/rules/refused_park.py`); 11 test files
(the round-1 test commit plus this round). The round-1 footprint line above overcounts by one: the
range changed 16 product files (1 new, 1 deleted), not 15.

| Row | Result | Change |
| --- | --- | --- |
| A1 | DONE | `_plan_rows` opens at the oldest PO `session.started` in the current log (`min`, not `max`). Two tests: the oldest opens the row, and a restart after the deadline still rings. |
| A2 | DONE | `ReconcileRunsUseCase` reads `refused` and parks a `claimed` run through the same `runner:park:<story>:<claim>` and `runner:park-item:` keys, then `ParkStoryCommand` and the DM wake. |
| A3 | DONE | A resume resets the turn but keeps `last_outcome_at`; `LaunchSessionHandler` carries the mark into the resumed registry entry. `/clear` still clears it. |
| A4 | DONE | Both park appends are guarded; a store fault on the move logs and leaves the run `claimed`, so the next reconcile parks. |
| A5 | DONE | The blocked result test asserts its reason again (and the path holds no `*`). |
| A6 | DONE | The park test drives `_dispatch` twice for one claim, so the second call reaches the park's own guard; renamed to say so. |
| A7 | DONE | The refresh fault was already logged; a new test pins the log and the accepted merge. A claim-after-merge test proves the first claim reads the refreshed `gate/merge` (no `CF411`). |
| A8 | DONE | Plan approval reads `PLAN_SUBJECTS` (`split`, `new-epic`) and the canonical `DECISION` / `DECISIONS_LOG` from `rules/decision.py`; no duplicate literals. |
| A9 | DONE | Closed in round 1: the `deadline=None` fixture is a real deadline. |
| A10 | DONE | The Lab-held test asserts `DispatchHeld`. Reverting the raise to `FactoryError` makes it fail. |
| A11 | DONE | Replay asserts the refreshed tree; the split-decision loader test (round 1); the plan-window negative cases are the A1 tests; a runner test runs the registered `clocks.sweep-obligations` entry; a health-record test pins `open the Plan PR for the next unit`. |

**Not fixed:** blind M1 (a plan read fault counts as present) remains the approved spec decision; it
logs and never rings the PO. Recorded, not changed.

### Red → green

- A1/A8 red: the oldest-session and `new-epic` tests failed with the row anchored on the newest start
  and settled only by `split`.
- A2 red: no park record and no DM notice after a refused reconcile dispatch.
- A3 red: `(0, NOW, started) == (0, NOW, None)` — the resume cleared the mark.
- A4 red: `OSError: the store is full` escaped `execute`.
- A10 red: with `raise FactoryError` the test failed on the type; restored afterwards.

A5–A7 and A11 are verification gaps: their tests were green at once because the round-1 code was
correct. The replay-refresh and A10 tests were shown to go red by a mutation, then restored.

### Decisions and deviations

- **A1 supersedes plan Q2 / spec decision 1.** The code now opens the row at the oldest
  `session.started`, the Factory start the design names (`obligations.md:26`), not the newest. The
  spec's settled decision 1 still says "newest"; it is stale and needs the leader's correction.
- **A8 imports the canonical constants** from `rules/decision.py` (M5), instead of declaring
  `DECISION`, `SPLIT` and a new `PLAN_SUBJECTS` in `obligations.py` as plan task 8 worded.
- **A2 shares the record builders and keys, not the write loop.** `rules/refused_park.py` owns the
  move/notice shape and both keys; each use case keeps its own append-and-wake sequence because no
  shared write layer exists without a new design row. Smell check: Duplicated Code accepted for that
  reason; the keys cannot drift.
- **A7 needed no product edit.** `_refresh_plan_tree` already logged its refusal; this round pins it.

### Gates (AGENTS.md section 9, in order)

On `2f14f683`:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7250 passed in 468.96s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

### Open

- UAT `TC-9.21-01` is NOT RUN; no VM in this round.
- Spec decision 1 (newest start) is stale after A1 (oldest). One line for the leader or the
  epic-close correct-course.

## Round 3

Head `df491f35` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`. No merge, no push.
Rows come from `review-9-21-edge-r2.md`, the leader's M3 row, and the gap-r2 rows.

| Row | Result | Change |
| --- | --- | --- |
| E1 | DONE | The sweep takes `factory_start` (the runner's own start, `RUNNER_STARTED_AT`) and passes it to `open_obligations`. The plan row opens at the oldest PO `session.started` at or after it; a push or split decision before it does not settle. |
| E2 | DONE | Each run-log read in the reconcile loop is caught per record; a fault skips that Story and the next loop retries. Every park `find_by_request_id` is guarded in both use cases; a fault logs and leaves the claim. |
| E3 | DONE | The keyed DM notice and wake are written before the park move. A notice fault leaves the run claimed, so the next reconcile re-dispatches and retries; a move fault finds the notice and writes no duplicate. |
| E4 | ACCEPTED | The runner's park writes no cost reading. The next move's cumulative reading carries the delta; attribution, not the total, is off. Not changed. |
| E5 | ACCEPTED | A PO `session.started` with no readable time opens no row, silently. The current-start filter can also skip it; recorded, not changed. |
| E6 | DONE | The `RESET_SOURCES` comment now says a resume keeps the outcome mark and only `/clear` clears it. |
| E7 | DONE | `test_should_keep_the_plan_row_open_when_another_decision_subject_is_recorded` pins a `silver-pr` answer not settling the plan row. |
| M3 | DONE | `overdue_actions` and `_maintain_health` count only rings and health rows at or after the row's `opened_at`; the plan row's write key also names its opening. Run 1 rings, a restart opens a new row, run 2 rings again exactly once. |
| gap 1 | DONE | Failing-store tests cover the notice append, the two reconcile lookups, and the story-side park lookups; each asserts the retry writes the park and one notice. |
| gap 2 | DONE | `test_should_open_the_plan_row_when_a_split_decision_is_before_the_factory_start` covers the decisions `at >= since` guard. |
| gap 3 | DONE | The A6 test seeds the keyed park record before its claim, so the state is claimed and the request-id guard is the branch that runs. |
| gap 4 | DONE | `test_should_keep_an_item_settled_when_a_resume_reports_its_start` runs the real resume use case, then `open_obligations` over the saved session and an acked item: no row, no ring. |

### Decisions and open

- **The Factory start is the runner process start** (`RUNNER_STARTED_AT`), the only start time the runner
  records today. That fixes a new runner over a persistent `.factory`. If a court is restarted inside one
  runner process, this boundary is older than the new court; `control.start` would have to record its
  own start for that case. Reported, not built.
- **Plan writes name their opening** (`_record_key`): only the `plan:` row needs it, because its key is
  shared across runs. Other rows already name the record that opened them.
- **A4's test changed with E3:** a failed park move now leaves the DM notice written (the ring is not
  lost), so it asserts one item beside the claimed run.

### Gates (AGENTS.md section 9, in order)

On `df491f35`:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7264 passed in 486.24s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

### Open

- UAT `TC-9.21-01` is NOT RUN; no VM in this round.
- E4 and E5 are accepted as low, recorded above.

## Round 4

Head `e3bf3366` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`. No merge, no push.
Rows come from the gap-r3 batch and the blind-r3 M1 correction.

| Row | Result | Change |
| --- | --- | --- |
| Anchor (M1) | DONE | The plan window is the oldest `session.started` of the PO's newest `session_id`. A resume or runner restart keeps the id and the window; a PO restart with a new id opens a new window; an earlier session's push or decision does not settle. `RUNNER_STARTED_AT` and the caller-supplied start are gone. |
| wiring test | DONE | Reworked to the new anchor: `test_should_ring_the_current_po_session_from_the_registered_sweep` seeds an old session A and the current B, runs the registered `clocks.sweep-obligations` entry, and asserts the ring names B. There is no runner value left to drop. |
| Escalation key | DONE | `_escalate` already used `_record_key`; `test_should_open_a_second_plan_escalation_when_a_new_session_reopens_the_row` pins two openings, two escalation records and two distinct commands. |
| A6 guard | DONE | The test now answers the park lookup with an existing record (`AnsweringFindStore`); `if not known:` → `if True:` writes a second move and fails. |
| health opening | DONE | `_maintain_health` keeps a problem only while a health record of the current opening exists, so an earlier opening's problem is removed on a new window. Pinned by `test_should_remove_an_older_runs_plan_health_problem_on_a_new_opening`. |
| read guard | DONE | The per-record read catches `KeyError` and `ValueError` too; a parametrized test keeps the next Story dispatching. |
| move-append guard | DONE | A reconcile test fails the park-move append once and asserts the next pass writes exactly one move and one notice. The story-side guard had the same test since round 3. |
| dedupe hit | DONE | The notice-found `return True` is exercised by the park-record read-fault retry test (one notice, one move); recorded here rather than adding a separate case. |

The anchor mutation (oldest start overall) fails three rule tests; the A6 `if True:` mutation fails its
test. Both restored after the probe.

### Gates (AGENTS.md section 9, in order)

On `e3bf3366`:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7271 passed in 459.55s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

### Open

- UAT `TC-9.21-01` is NOT RUN; no VM in this round.

## Round 5

Head `de84834e` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`. No merge, no push.
Rows come from the blind-r4 `/clear` finding, the gap-r4 tests, and the verifier's docs row.

| Row | Result | Change |
| --- | --- | --- |
| `/clear` anchor | DONE | The sweep passes the registry's PO `session_id` and `last_stop_at` to `open_obligations`. A current id with no logged start opens the window at the clear time and names the newest start record; a push after the clear settles it; a resume or runner restart with the same id keeps the window. |
| failed append | DONE | Tests assert no `ParkStoryCommand` on the pass whose move append failed, and exactly one on the next pass, in both the reconcile and story paths. |
| folded notice | DONE | Tests use a store whose notice lookup misses and whose append folds an existing record; the park proceeds and no second wake is sent, in both paths. |
| spec AC 5 | DONE | The row now states the PO-session window (newest id, oldest start of it, the `/clear` variant) and names `split` and `new-epic`; decision 1 carries the `/clear` case too. |

Mutations proved each test: ignoring the registry id failed both `/clear` tests; `return` → `pass` on a
failed move append failed both park-command tests; dropping the folded-notice `return True` failed both
wake tests. All restored.

### Gates (AGENTS.md section 9, in order)

On `de84834e`:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7276 passed in 474.61s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

### Open

- UAT `TC-9.21-01` is NOT RUN; no VM in this round.

## Round 6

Head `0b55a1c1` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`. No merge, no push.
Rows come from blind-r5 M1 and gap-r5 M2.

| Row | Result | Change |
| --- | --- | --- |
| clear record | DONE | The clear branch of `RegisterSessionStartUseCase` appends a `session.started` for the new id at clear time, beside the registry rebind, with the entry's profile/runtime and the request's cwd. A missing profile logs and skips the record; a write fault is logged, never fails the hook. |
| anchor | DONE | The window is the oldest `session.started` of the newest PO session id. A resume or restart keeps the id; a new session id opens a new one; the clear start opens the window at the clear. |
| `last_stop_at` path | DONE | Removed from `_plan_rows`, `open_obligations` and the sweep; the registry PO lookup is gone. |
| tests | DONE | Clear start opens and rings (rule + sweep); a push in the cleared turn settles; a stop/start with the same id keeps the window; a new PO id opens a new window; the newest-id test seeds two starts and asserts the newer wins; the clear write itself is pinned by a use-case test. |

Mutations proved each: removing `_record_clear` failed the write test; oldest-start-overall failed the
clear, stop/start, newest-id and sweep-clear tests. Both restored.

### Gates (AGENTS.md section 9, in order)

On `0b55a1c1`:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7279 passed in 455.31s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

### Open

- UAT `TC-9.21-01` is NOT RUN; no VM in this round.
