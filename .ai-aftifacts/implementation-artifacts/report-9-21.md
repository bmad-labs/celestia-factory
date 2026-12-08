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
