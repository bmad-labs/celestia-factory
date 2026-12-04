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
