# Build report — Story 9.3: The build-result waits for the PR and wakes the App Validator

Branch `feat/9-3-build-result-waits`, base `f998d7c` (clause 8 `[timeouts]` schema on top of `main`
`074e9df`). Plan: `plan-9-3.md`. Story record:
`spec-9-3-the-build-result-waits-for-the-pr-and-wakes-the-app-validator.md`.

## Files

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/rules/build_result.py` | `PRE_BUILD_STATUSES`; `build_outcome` writes nothing at `draft`/`ready-for-dev`/`in-progress`; new `result_for_head` and `pr_wait_outcome` |
| `runtime/celestia/shared/domain/rules/session_end.py` | New: the one `session.ended` field set and request id for both writers |
| `runtime/celestia/shared/domain/entities/config.py` | New `TimeoutSettings` (5/15/5) and `FactorySettings.timeouts` |
| `runtime/celestia/shared/config/load_config.py` | Reads `[timeouts]` into the typed settings; absent keys keep RD-1 defaults |
| `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py` | PR proof (`fetch`, `origin/<branch>`, `find_pr`, `read_pr`), the wait and its memory, the Validator ring and the late ring |
| `runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py` | A Dev save outside a stop records `session.ended` `story-end` (`final_save: true`) |
| `runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py` | Uses the shared `session_end_fields` / `session_end_request_id`; no behaviour change |
| `runtime/celestia/apps/runner_app.py` | Passes `github`, `app_token`, `config_repository` and the registry to the two use cases |
| Tests | `test_read_build_result_usecase.py`, `test_build_result.py`, `test_confirm_final_save_usecase.py`, `test_load_config.py` |
| UAT | `tests/uat/testcases/TC-9.3-01-a-build-reaches-the-validator-with-no-nudge.md` and its `test-plan.md` row, both NOT RUN |

No new dependency. `shared/domain/` still imports the standard library only (the new rule module and the
pure helpers do).

## Red before the fix

The plan's first test, `test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head`,
ran with the PR proof disabled (the old "any in-review writes a result" behaviour) and failed:

```text
>       assert (case.results(), case.bus.commands, answer.to_data()) == ([], [], {})
E       AssertionError: assert ([Record(id='...ry-end')], {}) == ([], [], {})
E         At index 0 diff: [Record(... kind='run.build-result', request_id='runner:build:4-5:3f9a1c2b7d4e:0',
E         fields=...'status': 'in-review'...)] != []
FAILED ...::test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head
1 failed in 0.19s
```

The proof was reverted before the gates.

## New and changed tests

- AC1: `test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head`,
  `test_should_write_no_result_when_the_remote_branch_lags_head_even_with_an_open_pr`.
- AC2: `test_should_write_the_result_end_the_session_and_wake_the_dm_and_the_validator_when_the_branch_and_pr_hold_head`,
  `test_should_wake_the_dm_and_end_the_dev_agent_when_the_result_is_written` (extended with the Validator).
- AC3: `test_should_write_a_blocked_result_naming_the_head_when_build_pr_wait_min_passes_with_no_pr`,
  `test_should_write_nothing_when_the_wait_has_not_passed_at_a_second_read`,
  `test_should_answer_the_wait_state_when_an_in_review_head_has_no_pr` (0/14/15/16 minutes),
  `test_should_answer_no_wait_state_when_the_first_sighting_is_unknown`,
  `test_should_pass_the_outcome_through_when_the_pr_is_not_the_question`.
- AC4: `test_should_write_nothing_when_the_turn_ends_with_the_spec_short_of_a_verdict` (three statuses),
  `test_should_write_nothing_when_the_flip_is_not_committed_and_the_spec_is_still_in_progress`, and three
  new `build_outcome` matrix rows.
- AC5: `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head`
  (two extra loop passes), `test_should_not_ring_the_validator_when_the_recorded_head_is_blocked`,
  `test_should_answer_the_recorded_result_when_this_attempt_names_the_head`,
  `test_should_answer_no_recorded_result_when_the_latest_attempt_names_another_head`.
- AC6: `test_should_record_story_end_when_a_dev_session_saves_with_no_stop_in_progress`,
  `test_should_keep_the_story_end_record_when_the_window_closed_tick_names_the_same_launch`,
  `test_should_write_no_end_when_a_non_dev_session_saves_with_no_stop`,
  `test_should_keep_the_stop_save_when_a_dev_session_saves_inside_a_stop`.
- AC7: no code change; existing `test_should_write_one_validating_move_with_the_sha_and_lab_when_the_validator_takes_the_story`
  and the `CF304` review tests prove it.
- Config: `test_should_read_the_timeouts_table_when_factory_toml_holds_one`,
  `test_should_keep_rd_1_defaults_when_factory_toml_holds_no_timeouts_table`.
- Replaced the two tests whose rule AC4 reverses: the old "spec never flipped" and "flip not committed"
  blocked cases now assert no result.

## Gates

| # | Gate | Count |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6054 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Targeted before the full run: 133 passed (`test_read_build_result_usecase.py`, `test_build_result.py`,
`test_confirm_final_save_usecase.py`, `test_load_config.py`).

## AC map

| AC | Status | Proof |
| --- | --- | --- |
| 1 | PASS | no result, no stop, no item while no PR holds HEAD |
| 2 | PASS | result at HEAD, `story-end`, DM and Validator items and wakes |
| 3 | PASS | `blocked`, `no PR at <head>` after 15 minutes |
| 4 | PASS | the three pre-build statuses write nothing |
| 5 | PASS | late PR rings each Agent once; blocked head not rung |
| 6 | PASS | final save writes `story-end` under the tick's key; the window-closed duplicate is refused |
| 7 | PASS | existing `validating` and `CF304` tests, untouched |

## Deferred items

- G1: the wait's first sighting lives in the use case memory, so a runner restart restarts the wait;
  owner `9.13` (the restart Story).
- G3: `modules.md:93` does not name the final-save `story-end` behaviour; owner the `9.5` doc-fix clause.
- A failed `fetch`/`gh` read counts as "not proven" and the wait still ends in `blocked` naming
  `no PR at <head>`, although the read failed; no record kind carries that error; owner 9.3 follow-up.
- `runtime/config/factory.toml` holds no `[timeouts]` table, so every install uses the RD-1 defaults;
  owner 9.3 follow-up.

## Open questions

- The `pr_wait_outcome` signature grew a `head` argument over the plan's five, because the `blocked`
  reason names the SHA. Behaviour matches the plan; the leader may prefer a different carrier.
- Should `_pr_at_head` also require the PR's state to be `OPEN`? `find_pr` is documented as the open-PR
  lookup, so the code trusts it; a `read_pr` check would add no fact the fake exercises.

## Verification limits

A real `gh` and `git fetch` round trip, a real court's timing around the PR, and the G1 restart are not
proven by the fakes. UAT `TC-9.3-01` is NOT RUN, not BLOCKED, for the reasons recorded in the Story
record: a live court on `factory-lab` costs 2+ hours and real tokens, the runtime must be on the product's
`origin/main`, Stories 9.6/9.4/9.1 are needed for a clean journey, and the guest Claude auth is
unverified this session.

## Fix round 1

Source: `triage-9-3-r1.md`, base `2d013e7`. T1–T12 fixed; T13 is the leader's plan wording; T14–T18 are
recorded in the Story record's deferred list with their owners.

| Id | Fix | Proven by |
| --- | --- | --- |
| T1 | `execute()` (the `Stop` hook) never fetches or calls `gh`: an `in-review` outcome returns `None`; `execute_loop()`/`_pass` proves the PR, writes, rings and stops. Blocked verdicts still land in the hook | `test_should_do_no_network_call_on_the_stop_hook_when_the_spec_is_in_review`; the AC1/AC2 tests now run hook then loop |
| T2 | The loop stops a live Dev session again when a result at `HEAD` exists | `test_should_stop_the_live_dev_agent_again_when_the_result_already_exists` |
| T3 | `_first_seen` keyed by `(story_id, head)`; earlier heads dropped; reset when the outcome leaves `in-review` | `test_should_wait_again_at_a_new_head_when_a_previous_head_waited` |
| T4 | The late-ring test asserts one item each and exactly two wakes across two passes | `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head` |
| T5 | The real tick runs after the final-save write and answers the first record | `test_should_keep_the_story_end_when_the_window_closed_tick_follows_a_final_save` |
| T6 | The proof requires `state == "OPEN"` | `test_should_write_no_result_when_the_pr_is_closed_at_head` |
| T7 | `_pr_at_head` answers None on a read fault; the wait continues and writes nothing | `test_should_keep_waiting_and_write_nothing_when_the_pr_read_fails` |
| T8 | The hook remembers moved evidence per `(story_id, head)`; the writing loop pass carries it | `test_should_move_the_run_evidence_out_of_the_worktree_when_the_result_is_read` |
| T9 | The request carries the caller's `session_id`; the Dev is matched by agent id and session id | `test_should_write_no_end_when_the_save_names_another_session_of_the_same_agent` |
| T10 | The stop state is re-read before the write; a stop in progress wins | `test_should_write_no_end_when_a_stop_starts_before_the_write` |
| T11 | A 2-minute `build_pr_wait_min` proves the wait reads the setting | `test_should_use_build_pr_wait_min_when_the_config_sets_two_minutes` |
| T12 | A PR at another head proves nothing | `test_should_write_no_result_when_the_branch_holds_head_and_the_pr_names_another` |

Other test changes: the live-session loop test became `test_should_write_nothing_on_the_loop_when_a_live_dev_session_has_no_verdict`;
the AC3 wait tests run the loop; the repeat-read and retry tests run the loop.

**Gates after fix round 1:** ruff format `1137 files already formatted`; ruff check `All checks passed!`;
pytest **6065 passed, 0 failed**; node **36 pass, 0 fail**.

**Deferred after round 1:** T14 → owner 9.13; T15 → accepted (G2); T16 → owner 9.4; T17 → owner 9.5;
T18 → owners 9.5 and a later Story for `metric_reading_stale_min`. Also the `[timeouts]` template gap and
the "read fault" record gap, both 9.3 follow-ups, are in the Story record.

**Not proven:** the same real-call and court limits as round 0; the fakes prove the decisions, not `gh`,
`git fetch` or a live court.

## Fix round 2

Triage `.ai-aftifacts/implementation-artifacts/triage-9-3-r2.md`; reviewed head `e638799`. One commit on
top of it.

| Row | Result | Change |
| --- | --- | --- |
| F1 | fixed | The wait is keyed by the attempt `(story_id, lab_loop)`, and `_forget_wait` drops it when the attempt writes its result, leaves `in-review`, or ends before a verdict. A re-dispatch at the same HEAD therefore waits its own `build_pr_wait_min`. The two docstrings that still claimed the hook writes the result (`reconcile_runs_usecase.py`, `delivery_controller.py`) and `execute_loop`'s own now-correct split are rewritten (F5). |
| F2 | fixed | `_evidence` is keyed by the attempt, `_kept_evidence` merges every read's moved paths into one list, and the result carries the whole list, so a commit made after the hook moved a file no longer loses it. The entry is popped when the result is written. |
| F3 | fixed | `_await_pr` sets the first sighting to `now` when `_pr_at_head` answers None, so time in which the absence could not be read never counts. A fault longer than the window no longer writes `blocked: no PR at <head>`. |
| F4 | fixed | `_pass` retries the `story-end` stop for any run with a live Dev session and a result at `HEAD`, before the `building` check, so a run the DM moved on no longer keeps a live Dev that wedges `CF602`. |
| F5 | fixed | Both stale docstrings name the new split; `read_build_result_usecase.py`'s `execute_loop` docstring is corrected with them. |
| F6 | fixed | A test drives `_pr_at_head` with a worktree on another Story's branch, whose `origin` ref and open PR do hold `HEAD`. Deleting the guard writes the result and fails it. |
| F7 | fixed | The Story record names head `e638799`, the 143 targeted tests it collects, and the round-2 counts. |
| F8 | refused, deferred to 9.4 | Not cheap in this Story: an immediate branch-shaped `blocked` would end a live Dev that is mid-rebase (`current_branch` answers None) or mid-rename, and the loop reads live sessions. The silent `setup/` branch rule is already deferred to 9.4 (T16), so a branch verdict now would pre-empt it. The wait still ends `blocked: no PR at <head>` after `build_pr_wait_min`. Owner `9.4`; the row is in the Story record's deferred list. |
| F9 | applied at `079ffba` by clause C10 | `01-claim-and-build.puml:111-123` and its `.svg` now draw the loop proof and the session end; `modules.md:93` names the final-save `story-end`. The earlier "not this round" note is superseded. |

New tests (`test_read_build_result_usecase.py`):

- `test_should_wait_again_when_a_new_attempt_starts_at_the_same_head` (fails when the wait is keyed by head)
- `test_should_carry_evidence_moved_at_an_earlier_head_when_the_result_lands_at_a_later_head` (fails when the evidence is keyed by head)
- `test_should_restart_the_wait_when_a_read_fault_outlasts_build_pr_wait_min` (fails when a fault leaves the clock)
- `test_should_write_the_blocked_result_when_the_wait_runs_out_after_a_read_fault` (the wait still ends)
- `test_should_stop_the_live_dev_agent_again_when_the_run_left_building` (fails at the old `building` gate)
- `test_should_write_no_result_when_the_worktree_is_on_another_story_branch` (fails with the guard deleted)

Revert check, one at a time: the use case at `e638799` fails F1–F4's four tests; deleting the two
`branch_is_ours` lines fails F6's test. Restored before the gates.

Gates after the fix: format **1137 files already formatted**; checks **All checks passed!**; **pytest
6071 passed, 0 failed**; installer **36 pass, 0 fail**. Targeted: `test_read_build_result_usecase.py` 55,
`test_build_result.py` 39, `test_confirm_final_save_usecase.py` 15, `test_load_config.py` 40 — 149.

**Not proven:** the same real-call and court limits as round 0. `tests/uat/run/2026-11-10-01/` was not
touched.

## Fix round 3

Triage `.ai-aftifacts/implementation-artifacts/triage-9-3-r3.md`; reviewed head `079ffba`. One commit on
top of it.

| Row | Result | Change |
| --- | --- | --- |
| G1 | fixed | The wait and the moved evidence are keyed by the Dev session that owns the attempt. The hook passes its own `session_id`; the loop reads the newest `session.started` for `f"{lab_id}-dev"` from its `sessions` log and falls back to the Lab loop count only when no launch record exists. A re-dispatch writes no `run.state-changed`, so the old `lab_loop` key inherited the dead attempt's window; the session id does not. |
| G2 | fixed | A proof fault writes no verdict and leaves the wait clock running. A lasting outage therefore still ends in `blocked` at the next successful read that finds no PR, instead of postponing the window forever. This replaces the round-2 F3 reset. |
| G3 | fixed | A test drives the wait reset: an `in-review` read starts the wait, an `in-progress` read clears it, and the next `in-review` read waits a full window. |
| G4 | fixed | The Story record names reviewed head `079ffba` and the reviewed gate counts (`6071` passed); the round-3 section names the new head's counts. |
| G5 | fixed | F8 has a deferred row with owner `9.4` (branch rules) in the Story record and an owner note in the round-2 table. |
| G6 | fixed | F9 is recorded as applied by clause C10 at `079ffba`; the stale "no design file touched" note is replaced. |
| G7 | fixed | The test module docstring now says the loop reads every `building` run, live Dev included, and retries a lost stop. |
| G8 | fixed | The Story record records the vocabulary: a court on `factory-lab` is drivable, only unscheduled, so `TC-9.3-01` is `NOT RUN`; `BLOCKED` stays for a case the agent cannot drive at all. |

New tests (`test_read_build_result_usecase.py`):

- `test_should_wait_its_own_window_when_a_new_session_takes_over_at_the_same_head` (fails when the loop count keys the wait)
- `test_should_not_carry_evidence_from_a_dead_session_into_the_next_attempt` (fails when the evidence key ignores the session)
- `test_should_write_the_blocked_result_when_a_read_fault_spans_the_wait_and_a_clean_read_finds_no_pr` (fails when a fault resets the clock)
- `test_should_write_the_result_when_a_read_fault_clears_and_the_pr_holds_head`
- `test_should_restart_the_wait_when_the_spec_leaves_in_review_within_one_attempt` (fails when the reset is deleted)

Revert check, one at a time: loop-count keying fails the new-session test; a shared evidence key fails the
dead-session test; `self._first_seen[key] = now` on a fault fails the fault-spanning test; deleting the
pre-verdict `_forget_wait` fails the leaves-`in-review` test. Restored before the gates.

Gates after the fix: format **1137 files already formatted**; checks **All checks passed!**; pytest
**6075 passed, 0 failed**; installer **36 pass, 0 fail**. Targeted: `test_read_build_result_usecase.py` 59,
`test_build_result.py` 39, `test_confirm_final_save_usecase.py` 15, `test_load_config.py` 40 — 153.

**Not proven:** the same real-call and court limits as round 0. `tests/uat/run/` was not touched.

## Final fix

Source: `triage-9-3-r4.md`, base `c0fd9e3`. H1, H2, H3 and L1 fixed; L2, L3 and L4 are accepted in the
triage and need no code.

| Id | Fix | Proven by |
| --- | --- | --- |
| H1 | `ReadBuildResultUseCase` takes `ClockApi`; the wait compares `clock.awake_since(first_seen).total_seconds` (`read_build_result_usecase.py:291`) with `wait_min * 60`. `pr_wait_outcome` takes awake `waited_seconds`, not a wall-clock pair. `runner_app.py` passes `outside.clock(records)` | `test_should_keep_waiting_when_a_logged_sleep_spans_the_wait_window`; `test_should_write_the_blocked_result_when_the_awake_time_reaches_the_wait_window` |
| H2 | `_attempt(story_id, ...)` keeps only `session.started` records whose `story_id` is this Story's, then takes the newest; the Lab loop count stays the fallback | `test_should_key_the_wait_to_its_own_story_when_the_lab_log_holds_two_stories` |
| H3 | The first sighting is set before `_pr_at_head`, so a fault at the first read starts the clock; a later clean read past the window blocks | `test_should_start_the_clock_at_a_faulting_first_read_and_block_at_a_clean_read_past_the_window` |
| L1 | `_forget_story(story_id, keep)` drops the Story's wait and evidence keys when its run leaves `building`, or keeps only the newest attempt when a newer session appears | `test_should_drop_the_storys_wait_and_evidence_when_its_run_leaves_building`; `test_should_drop_the_old_attempt_when_a_newer_session_starts` |

Revert check, one at a time: wall time in `_await_pr` fails the logged-sleep test; dropping the
`story_id` filter fails the two-Story test; moving `setdefault` after the proof fails the faulting-first-read
test; deleting both `_forget_story` calls fails the two L1 tests. Each was restored before the gates.

Gates after the fix: format **1137 files already formatted**; checks **All checks passed!**; pytest
**6081 passed, 0 failed**; installer **36 pass, 0 fail**. Targeted: `test_read_build_result_usecase.py` 65,
`test_build_result.py` 39 — 104 together.

**Not proven:** the same real-call and court limits as round 0. `tests/uat/run/` was not touched.
