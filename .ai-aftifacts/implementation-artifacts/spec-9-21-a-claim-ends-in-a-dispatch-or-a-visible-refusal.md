---
id: '9.21'
title: 'A claim ends in a dispatch or a visible refusal'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.21 A claim ends in a dispatch or a visible refusal

Source: `epics.md:2712-2739`. Requirements: FR-8, FR-27. Spine: AD-6 run-state owners
(`ARCHITECTURE-SPINE.md:340`, the runner parks a claim whose dispatch a live session refused), AD-26 obligations.
Design: `designs/09-story-pipeline/obligations.md:20` (`claimed` row, `claim_wait_min`), `:26` (`plan:<repo>`
row), `:43-44` (an `item:` row settles on the registry outcome mark), `designs/README.md` canon row `claimed` →
`parked` by the runner (`:187`) and D31, `configuration.md` and `factory-config.schema.json`
(`claim_wait_min` 10, `plan_wait_min` 15). Proposal sections 4.1-4.3 and 10.2 (N6, A3, A4); decisions D1, D3.
Findings J2, J3, J5 (`tests/uat/run/2026-12-08-01/findings.md`), N6 and P3 (`tests/uat/run/2026-12-08-02/findings.md`).

As the User,
I want every claim, every inbox item and the missing plan to have a deadline that can expire,
So that no Story and no plan waits in silence (FR-8, FR-27, AD-6, AD-26; journeys 2026-12-08, J2, J3, J5, N6).

## Story

- **J2, a claim with no deadline (2026-12-08-01).** The Review Lead sent PR #137 back at 20:26:48; the DM moved
  `reviewing → claimed` at 20:27:00; the dispatch was refused ("a live Dev Agent session … holds Story
  todo-cli.1"). No later loop retried: `reconcile_runs_usecase.py:100-106` skips a claimed run with a live Dev.
  The row had no deadline (`obligations.py:357-358` returns `None` for `CLAIMED`) and its refusal count stayed
  at 1 (`obligations.py:482-484`: `return row.refusals >= settings.dispatch_refusal_loops`). The Story stalled
  18 min 58 s.
- **J3, a refusal nobody sees.** `todo-cli.3` was claimed at 21:43:06 while the Lab's Dev was live on
  `todo-cli.2`. `DispatchStoryUseCase._refuse_while_live` (`dispatch_story_usecase.py:168-193`) raised
  `CF602`; `DispatchStoryHandler.execute` (`dispatch_story_handler.py:30-44`) logged it and returned `None`.
  The DM then asked the Dev to write a made-up `blocked` result, whose `spec_path` was the glob `3-*.md`
  (`spec_hint`, `story_spec.py:46`, written by `read_build_result_usecase.py:469`).
- **J5, a sync answer about the wrong head.** `execute_request_usecase.py:422-433` answers "main and staging
  agree at <main head>" after a Plan merge moved `staging`; the first claim then answered `CF411`, because the
  claim reads the plan from a merge tree that only the board sync refreshes (`sync_board_handler.py:198-206`,
  `_refresh_staging_tree`).
- **N6, no plan and nobody rung (2026-12-08-02).** The PO ended its turn at 03:12:47 with "Next: plan the Todo
  CLI…" and stopped. The court was silent 03:15:38-03:24:50; the plan started only after an unrelated ring. In
  2026-12-08-01 the first pass sat idle with no plan for 10 min (P3).
- **A3, an item answered by a GitHub write rings falsely.** `_item_settled` (`obligations.py:202-218`) reads
  records only. `pr open`, `comment` and `issue open` write none; the runner marks them in the registry
  (`Session.last_outcome_at`, `shared/domain/entities/session.py:40`), which the projection never reads.
- **A4.** The refusal count lives in memory (`shared/common/utils/dispatch_refusals.py:13`); D1's time deadline
  replaces it as the claimed row's deadline.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a `claimed` run with no `building` move for `claim_wait_min` | the sweep rings the Delivery Manager and writes `obligation.overdue` `rering`, and a runner restart rebuilds the same deadline | `epics.md:2720-2722` |
| 2 | a claim whose dispatch a live Dev session refused (`CF602`) | the runner writes the run `to: parked` with a reason that names the holder and rings the Delivery Manager, and no Agent writes a made-up `blocked` result | `epics.md:2724-2726` |
| 3 | a `blocked` build result for a Story with no spec file yet | its `spec_path` is a real path or empty, never a glob | `epics.md:2728-2729` |
| 4 | a `sync-staging` after a Plan merge | the answer names both the `main` and the `staging` head, and the first claim after the merge is not refused `CF411` | `epics.md:2731-2733` |
| 5 | a repo with no `factory-plan.yaml` at `staging`'s head and no push to a `plan/` branch since the start | a `plan:` obligation owned by the PO Agent rings it after `plan_wait_min` | `epics.md:2735-2736` |
| 6 | an inbox item whose owner answered with `pr open`, `comment` or `issue open` after the ack | the item's obligation closes on the owner's registry outcome mark, and no false ring follows | `epics.md:2738-2739` |

## Implementation Notes

### AC 1 — the claimed row gets a time deadline

- `shared/domain/entities/config.py:33-47` `TimeoutSettings` gains `claim_wait_min: int = 10` and
  `plan_wait_min: int = 15` (AC 5). `load_config.py:242` builds it from `[timeouts]`; the design schema already
  holds both keys; copy the shipped schema only if the design copy and `runtime/celestia/shared/config/schemas/`
  differ (they were synced at `19d73797`).
- `shared/domain/rules/obligations.py:357-358`: `if state == RunState.CLAIMED: return None` becomes
  `return opened_at + timedelta(minutes=settings.claim_wait_min)`. The docstring at `:353` ("None for the
  claimed row") changes with it.
- `_overdue` (`:482-485`) keeps its time branch only; `_action_deadline` (`:488-497`) loses its claimed-row
  fallback. `refused_dispatches` (`open_obligations`, `:63-84`, and `_run_rows` `:272`) is no longer needed for
  the deadline. Remove the parameter, `DispatchRefusals` (`shared/common/utils/dispatch_refusals.py`) and its
  wiring only if nothing else reads them (`grep -rn "DispatchRefusals\|refused_dispatches"`); the test
  `test_should_not_ring_a_claimed_row_when_a_restart_cleared_its_refusal_count`
  (`modules/clocks/usecases/test_sweep_obligations_usecase.py:572`) pins the old behaviour and is rewritten.

### AC 2 — the runner parks a refused claim

- The refusal is known only inside `DispatchStoryHandler.execute`
  (`modules/delivery/commands/handlers/dispatch_story_handler.py:30-44`), which returns `None` on any error, so
  `SetRunStateUseCase._dispatch` (`modules/story/usecases/set_run_state_usecase.py:201-210`) never sees it.
  Return the refusal to the caller (for example a `DispatchPresenter` with `refused: str` naming the holder,
  built from the `CF602` message) instead of `None`, and let `_dispatch` act on it.
- `_dispatch` then writes the `claimed → parked` move as the runner, with `reason` "the dispatch was refused:
  Lab <lab> holds a live Dev Agent session on Story <holder>", and sends the existing `ParkStoryCommand` path
  (`_park`, `:212-222`). The record is keyed `runner:park:<story_id>:<claim id>`, so a replay writes nothing twice.
- `shared/domain/entities/run.py:24` (`RUN_STATE_MOVES`): `(RunState.CLAIMED, RunState.PARKED)` gains `RUNNER`
  (canon row, `README.md:187`).
- The `CF602` for "this Story's own Dev is live" (`dispatch_story_usecase.py:181-185`) is the J2 shape after a
  send-back, not a Lab conflict. It does not park: AC 1's deadline rings the DM, who decides (AD-26).
- The ring to the DM is the park's own `notice` item through the existing wake path; no routing.

### AC 3 — `spec_path` is never a glob

`read_build_result_usecase.py:469`: `spec_path = paths[0] if paths else spec_hint(story_id)`. `spec_hint`
(`shared/domain/rules/story_spec.py:46`) returns a pattern (`…/stories/3-*.md`). `P_BUILD_RESULT.schema.json`
holds `spec_path` as `{"type": "string", "minLength": 1}`, so "empty" is not a legal value. Write the Story's
spec **folder** (`spec_folder(...)`, a real path) when no file matches: it is real, never a glob, and needs no
schema change.

### AC 4 — the sync answer and a fresh plan tree

- `execute_request_usecase.py:429-433`: read both `refs/remotes/main` and `refs/remotes/staging` from the gate and
  answer "`main` at <12>, `staging` at <12>"; the record key stays `sync-staging:<main head>`.
- The merge path resets the claim's plan tree to the new `staging` head before `request.done`.
  `SyncBoardHandler._refresh_staging_tree` (`modules/publishing/commands/handlers/sync_board_handler.py:198-206`)
  holds the operation. The merge lives in `delivery`; calling into `publishing` directly crosses modules, so add
  a small `RefreshPlanTreeCommand` (or reuse an existing command the merge path already sends) and send it on
  the bus after a successful Plan merge (`modules.md` row with it).

### AC 5 — the `plan:` row

- `open_obligations` (`obligations.py:63-84`) gains a `plan_present: bool` input (the rule stays pure). The sweep
  (`modules/clocks/usecases/sweep_obligations_usecase.py:82-97`) computes it with one `git` read of
  `.ai-aftifacts/implementation-artifacts/factory-plan.yaml` at the fetched `origin/staging` of the work clone
  (the same read the claim uses); an unreadable answer counts as present, so a fault never rings the PO.
- Row (`obligations.md:26`): key `plan:<repo>`, owner `po`. The window opens at the oldest
  `session.started` of the PO's newest session id: a resume or restart keeps that id and the window, a new
  PO session opens a new one, and a `/clear` writes a `session.started` for its new id at the clear, so the
  window opens there. It is settled by a `branch.pushed` whose `branch` starts with `plan/` or a
  `decision.recorded` with `subject: split` or `new-epic` after that time; deadline `plan_wait_min` after
  the opening. `branch.pushed` lives in `pushes.jsonl`, which `read_obligation_logs` already reads
  (`shared/files/repositories/obligation_logs.py:21`, `FACTORY_LOGS`).
- The ring text names the fact only: "No plan exists at `staging`'s head and no Plan branch was pushed since
  <time>." The PO decides what to do (AD-26).

### AC 6 — the registry outcome mark settles an item

`_item_rows` (`obligations.py:159-194`) and `_item_settled` (`:202-218`) gain the sessions: an item is settled
when its owner's `last_outcome_at` (`session.py:40`) is at or after the ack time. `open_obligations` already
receives `sessions` (`:65`); pass them through. `check_turn_outcome_usecase.py:136` calls the same function and
needs no change beyond the signature.

### Layers

- `obligations.py` stays pure (standard library and domain types, D18). `git` and the registry are read in the
  use cases.
- Every runner write keeps a request id key, so a replayed loop writes nothing twice.

### Design decisions settled before the build

1. "Since the Factory start" (`obligations.md:26`) reads as the PO's **current session**: the oldest
   `session.started` whose `session_id` is the newest one in the log. A resume or a restart keeps the same
   session id and the same window; a new PO session id opens a new one; a `/clear` writes a
   `session.started` for its new id at the clear, so the window opens at the clear. An earlier session's
   push or decision cannot settle it.
2. AC 3's "or empty" is met by the spec folder path, because the record schema forbids an empty `spec_path`.
3. A refusal because this Story's own Dev is live does not park (it is J2, covered by AC 1); only a Lab held by
   another Story's live Dev parks (J3, D3).

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_obligations.py` — **first, from the run:** `test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00`, then `test_should_build_the_same_claimed_deadline_when_the_records_are_read_twice`; `modules/clocks/usecases/test_sweep_obligations_usecase.py` — `test_should_ring_the_dm_when_a_claimed_row_passes_claim_wait_min` (replaces `:572`); `shared/config/test_load_config.py` — `test_should_read_claim_wait_min_and_plan_wait_min_when_timeouts_set_them` |
| 2 | `modules/story/usecases/test_set_run_state_usecase.py` — **first, from the run:** `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live`, then `test_should_not_park_when_the_storys_own_dev_is_live`, `test_should_write_one_park_when_the_claim_is_replayed`; `modules/delivery/commands/handlers/test_dispatch_story_handler.py` — `test_should_return_the_refusal_naming_the_holder_when_the_dispatch_answers_cf602`; `shared/domain/entities/test_run.py` — `test_should_allow_the_runner_to_park_a_claimed_run` |
| 3 | `modules/delivery/usecases/test_read_build_result_usecase.py` — **first, from the run:** `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3` |
| 4 | `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_name_main_and_staging_heads_when_sync_staging_answers`, `test_should_refresh_the_plan_tree_when_a_plan_pr_merges` |
| 5 | `shared/domain/rules/test_obligations.py` — **first, from the run:** `test_should_open_a_plan_row_for_the_po_when_no_plan_exists_and_no_plan_branch_was_pushed`, then `test_should_settle_the_plan_row_when_a_plan_branch_is_pushed`, `test_should_open_no_plan_row_when_the_plan_is_present`; `modules/clocks/usecases/test_sweep_obligations_usecase.py` — `test_should_count_the_plan_as_present_when_the_git_read_fails` |
| 6 | `shared/domain/rules/test_obligations.py` — `test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack`, `test_should_keep_an_item_open_when_the_outcome_mark_is_before_the_ack` |

## UAT

`tests/uat/testcases/TC-9.21-01-a-claim-ends-in-a-dispatch-or-a-visible-refusal.md`. NOT RUN until the build.

## Verification

Round 6 head `0b55a1c1`; four gates in `AGENTS.md` section 9 order, 2026-12-09:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7279 passed in 455.31s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

Round 5 head `de84834e`; gates were `1182 files`, `All checks passed!`, `7276 passed in 474.61s`,
`37 pass`.

Round 4 head `e3bf3366`; gates were `1182 files`, `All checks passed!`, `7271 passed in 459.55s`,
`37 pass`.

Round 3 head `df491f35`; gates were `1182 files`, `All checks passed!`, `7264 passed in 486.24s`,
`37 pass`.

Round 2 head `2f14f683`; gates were `1182 files`, `All checks passed!`, `7250 passed in 468.96s`,
`37 pass`. Round-1 gates at `6485271c` were `1181 files`, `All checks passed!`, `7239 passed`,
`37 pass`.

Red evidence before the code:

- AC 1: `test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00`
  failed with `FAILED …test_obligations.py…`, and the config test failed with
  `AttributeError: 'TimeoutSettings' object has no attribute 'claim_wait_min'`.
- AC 2: `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live` failed with
  `ValueError: not enough values to unpack (expected 2, got 1)` — one state record, no park.
- AC 3: collection failed with `ImportError: cannot import name 'spec_folder_hint'`.
- AC 4: the sync answer read `main and staging agree at <main>`, and the refresh test found no file at
  `gate/merge`.

Round 2 red evidence before the fixes:

- A1/A8: `test_should_open_the_plan_row_at_the_oldest_po_session_when_the_po_restarted` and
  `test_should_settle_the_plan_row_when_a_new_epic_decision_is_recorded` failed; the row used the
  newest session and settled only on `split`.
- A3: the resume tests failed with `assert (0, NOW, started) == (0, NOW, None)`: the outcome mark was
  cleared.
- A2: `test_should_park_a_claimed_run_when_the_dispatch_answers_a_refusal` failed: the reconcile
  dropped the refused answer, so no park and no DM notice.
- A4: `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails` raised `OSError: the
  store is full` out of `execute` instead of leaving the run claimed.
- A10: the same test with `raise DispatchHeld` reverted to `raise FactoryError` failed with the plain
  `FactoryError` type, so the assertion separates the two.

Round 3 red evidence:

- E1: dropping the `factory_start` filter failed four tests, including
  `test_should_open_the_plan_row_at_the_factory_start_when_an_older_run_pushed_a_plan`.
- M3: dropping the opening from the plan row's write key failed
  `test_should_ring_a_reopened_plan_row_once_when_a_second_factory_run_starts`.
- E2/E3: the read-fault and notice-fault tests failed against the move-first code; the notice append
  fault left the run parked with no DM item.

Round 4 red evidence:

- Anchor: dropping the session-id window (oldest start overall) failed
  `test_should_open_a_new_plan_window_when_the_po_restarts_with_a_new_session_id`,
  `test_should_open_a_new_plan_row_when_a_second_factory_run_starts`, and the split-decision case.
- A6: `if not known:` → `if True:` failed
  `test_should_write_one_park_when_the_keyed_park_record_precedes_the_claim`.

Round 5 red evidence:

- `/clear`: ignoring the registry id failed `test_should_open_the_plan_row_at_the_clear_when_the_new_session_has_no_start`
  and `test_should_ring_the_po_when_a_clear_starts_a_new_session_id`.
- Failed park-move append: `return` → `pass` sent the park command and failed both
  `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails` and
  `test_should_park_on_the_next_pass_when_the_park_move_append_fails`.
- Folded notice: dropping the early `return True` sent a second wake and failed both
  `test_should_park_when_the_notice_append_folds_an_existing_item` tests.

Round 6 red evidence:

- Clear record: removing `_record_clear` failed `test_should_write_a_session_started_record_for_the_clear_session_id`.
- Anchor: using the oldest start overall failed the clear-start, stop/start, newest-id and sweep-clear tests.

UAT `TC-9.21-01`: NOT RUN.

UAT: the standalone case was not run in the batched pass; the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, verdict PASS) exercises this Story's shapes. The journey had 0 `turn.ended` with `next: unsettled` and no silent gap over 566 s.
