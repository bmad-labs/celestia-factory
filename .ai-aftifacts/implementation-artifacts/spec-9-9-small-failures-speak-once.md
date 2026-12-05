---
id: '9.9'
title: 'Small failures speak once'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: 'af9112dc'
---

# 9.9 Small failures speak once

Source: `epics.md:2424-2442`. Requirements: FR-27. Capability: CAP-9 (`SPEC.md:127-133`). Decisions:
D13, D14, D15; RD-2, RD-5.

As the User,
I want a health row, a stuck draft and a terminated Agent to cost me one clear sentence,
So that real problems are visible above the noise (FR-27).

## Story

`changed_dependencies` reported a Story the base plan did not hold as a change from an empty list, so a
Plan PR that added a Story wrote `depends_on changed from none …`. A missing ProjectV2 board wrote only
the `board:sync` health problem, once per sync, with no onboarding ask. `stop` ended Agents and printed
the terminal sentence alone; only a log line recorded a missed final save. `control.hold` changed the
hold flag and nothing else, so a destructive draft could sit in an idle Agent's prompt line with no
record of who cleared it.

Now a Story the base plan lacks is marked `is_new`, and the dependency report skips it; an existing
Story that gains its first dependency writes `depends_on gained …`, never `from none`. A missing board
writes one Delivery Manager `notice` keyed by the project number while the `board:sync` health problem
stays for `celestia status`. A finished stop carries `ended` from its own shutdown record, and
`celestia stop` prints one line per ended Agent before the terminal sentence. `celestia hold <agent>
--clear-draft` reads an idle Agent's prompt line first, sends `Escape` then `C-u`, and appends one
`hold.draft-cleared` record with the text; any other state is `CF302`.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a plan merge that changes `depends_on` | no `depends_on changed from none` row; the diff is against the previous plan revision | `epics.md:2432-2433` |
| 2 | a missing ProjectV2 board | one onboarding item names the board, not one row per sync | `epics.md:2435-2436` |
| 3 | `stop` ends an Agent mid-step | the summary names every Agent it terminated and why | `epics.md:2438-2439` |
| 4 | a queued draft clears | the cleared text is in a record | `epics.md:2441-2442` |

## AC to test

| AC | Test |
| --- | --- |
| 9.9-1 | `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_write_no_dependency_problem_when_a_new_story_lists_its_depends_on`, `test_should_write_one_dependency_row_when_an_existing_story_gains_a_depends_on`, `test_should_write_the_previous_list_when_an_existing_story_moves_a_dependency`; `shared/domain/rules/test_plan_change.py` — `test_should_mark_a_story_the_base_plan_lacks_as_new_when_it_lists_a_depends_on`, `test_should_mark_a_new_story_when_the_plan_count_does_not_change` |
| 9.9-2 | `modules/publishing/commands/handlers/test_sync_board_handler.py` — `test_should_write_one_board_notice_when_the_board_does_not_exist`, `test_should_write_no_second_notice_on_the_next_sync`, `test_should_write_no_board_notice_when_the_sync_fails_for_another_reason` |
| 9.9-3 | `modules/control/usecases/test_get_status_usecase.py` — `test_should_list_each_ended_agent_with_its_reason_when_the_stop_is_finished`, `test_should_list_five_ended_agents_with_their_own_reason_when_the_stop_is_finished`, `test_should_list_no_ended_agent_when_the_record_is_not_a_factory_stop`, `test_should_validate_the_status_data_against_the_published_schema`; `shared/transports/cli/test_runner_commands.py` — `test_should_name_each_terminated_agent_and_its_reason_when_stop_finishes` |
| 9.9-4 | `modules/control/usecases/test_set_hold_usecase.py` — `test_should_clear_the_draft_and_record_the_text_when_the_agent_is_idle`, `test_should_refuse_cf302_when_the_agent_is_not_idle`, `test_should_refuse_cf302_when_a_stop_is_in_flight`, `test_should_refuse_cf302_and_send_no_key_when_the_pane_is_in_copy_mode`, `test_should_refuse_cf302_and_send_no_key_when_no_prompt_line_is_read`, `test_should_send_no_key_when_the_record_cannot_be_written`, `test_should_write_one_record_when_the_same_clear_is_asked_twice`, `test_should_keep_the_hold_flag_when_clear_draft_is_asked_alone`, `test_should_refuse_cf302_when_neither_hold_nor_clear_draft_is_given`, `test_should_refuse_cf101_when_hold_is_null`, `test_should_refuse_cf102_when_clear_draft_names_an_agent_with_no_session`; `shared/domain/rules/test_prompt_draft.py` — `test_should_read_no_text_when_the_hint_is_the_only_visible_line`, `test_should_keep_only_the_typed_text_when_a_hint_sits_beside_it`, `test_should_keep_every_line_when_the_draft_wraps`, `test_should_answer_none_when_the_capture_holds_no_prompt_line`, `test_should_strip_sgr_and_other_terminal_controls_from_the_text`; `modules/control/test_control_controller.py` — `test_should_refuse_cf302_when_hold_names_neither_action`; `apps/test_cli_app.py` — `test_should_send_clear_draft_alone_when_hold_runs_with_clear_draft` |

## Implementation Notes

- **G1 board notice.** `board_is_missing(message)` is true only for GitHub's "Could not resolve to a
  ProjectV2" or `HTTP 404`. `SyncBoardHandler._ask_for_the_board` writes one `notice` to
  `delivery-manager` with request id `runner:board-onboarding:<project number>`; the record store
  returns the first item on every later sync, so one board costs one item. The health problem is written
  and cleared as before.
- **G2 ended steps.** `GetStatusUseCase` reads the shutdown record once and answers `ended` only for a
  `stop` mode, from its `DONE` steps: `{name, reason, final_save}`. `celestia stop` prints
  `<name> was ended (<reason>); no final save.` or `…; its final save was kept.` on the progress stream
  before the terminal sentence. A malformed or absent field prints no line and never an error.
- **D13 new Story.** `DependencyChange.is_new` is set when the base plan lacks the Story. The report
  skips it; an existing Story whose `before` is empty writes `depends_on gained <after>`.
- **RD-2 clear draft.** `SetHoldRequest` accepts `hold`, `clear_draft`, or both, and refuses neither with
  `CF302`; a `hold: null` is `CF101`. The use case refuses a non-`idle` Agent, a stop in flight, a pane
  in copy mode and an unreadable prompt line before any key. It reads `prompt_text`, appends the record,
  and only then presses `Escape` and `C-u`; a failed write sends nothing. The record is
  `runner:hold:draft-cleared:<agent>:<second>` and carries the session id and the text, cut at 4000.
  `--clear-draft` alone sends no `hold` field, so the flag does not move.
- **C30 landed.** Clause 30 adds `control.status.ended` as `{agent_id, reason, at}`; the schema test in
  `test_get_status_usecase.py` validates the presenter against it. The CLI prints a display name from
  the `agents` rows the answer carries, and the terminal sentence stays last.
- **Dependency flag default.** `is_new` defaults to `False`, so every existing caller and equality test
  keeps its meaning.
- **UAT.** `TC-9.9-01` covers the dependency row, the stop's ended lines and the clear-draft record. AC2
  is unit-proven because changing the guest's board number would alter the court for the whole run.

## Verification

Branch `feat/9-9-small-failures-speak-once`, from `main` at `af9112dc`.

**Red before the fix.** Before any code change:

```text
FAILED .../test_should_write_no_dependency_problem_when_a_new_story_lists_its_depends_on
FAILED .../test_should_write_one_dependency_row_when_an_existing_story_gains_a_depends_on
FAILED .../test_plan_change.py::test_should_mark_a_story_the_base_plan_lacks_as_new_when_it_lists_a_depends_on
  TypeError: DependencyChange.__init__() got an unexpected keyword argument 'is_new'
```

The one test that reported the current defect quoted the row:
`Story 3-1 depends_on changed from none to 3-2` against the expected `Story 3-1 depends_on gained 3-2`.

**Gates**

1. `ruff format --check` — 1151 files already formatted.
2. `ruff check` — All checks passed.
3. `pytest` — **6673 passed, 0 failed** (6 min 33 s).
4. `node --test "installer/**/test_*.mjs"` — 37 pass, 0 fail.

**UAT:** `TC-9.9-01` is `NOT RUN (drivable, unscheduled)` with a Control PARTIAL gate. No VM and no
`tests/uat/run/` folder was used.

**Not proven:** the live court's Plan merge, a real stop with a live Agent, and a real typed pane on
`factory-lab`.

## Diff

| File | Change |
| --- | --- |
| `shared/domain/rules/plan_change.py` | `DependencyChange.is_new`; `changed_dependencies` marks a Story the base lacks |
| `modules/delivery/usecases/execute_request_usecase.py` | `_reconcile_dependencies` skips a new Story; an empty `before` reads `gained` |
| `shared/domain/rules/board.py` | `board_is_missing` recognises only an absent ProjectV2 |
| `modules/publishing/commands/handlers/sync_board_handler.py` | one `notice` per project number while the board is missing |
| `modules/control/models/presenters/status_presenter.py` | `EndedStep` and `StatusPresenter.ended` |
| `modules/control/usecases/get_status_usecase.py` | `_ended_steps` reads the stop record's `DONE` steps |
| `shared/transports/cli/runner_commands.py` | `_ended_lines`, printed before the terminal sentence |
| `modules/control/models/requests/set_hold_request.py` | `hold` optional, `clear_draft`, `CF302` when neither |
| `modules/control/usecases/set_hold_usecase.py` | idle guard, read-before-keys, `hold.draft-cleared` |
| `shared/domain/rules/prompt_draft.py` | `prompt_line_text` |
| `apps/cli_app.py` | `hold --clear-draft` sends the field alone |
| `apps/runner_app.py` | the handler and use case get records, tmux and the stop record |
| Tests | the seven files in AC to test, plus `modules/control/usecases/fakes.py` and the controller exact-shape tests |

## Fix round 1

| Row | Fix | Test |
| --- | --- | --- |
| Clear-draft safety (high) | A copy-mode pane, an unreadable prompt line and a failed record write send no key; the record lands before `Escape`/`C-u`; a same-second repeat returns one record and no key | `test_should_refuse_cf302_and_send_no_key_when_the_pane_is_in_copy_mode`, `test_should_refuse_cf302_and_send_no_key_when_no_prompt_line_is_read`, `test_should_send_no_key_when_the_record_cannot_be_written`, `test_should_write_one_record_when_the_same_clear_is_asked_twice` |
| Prompt capture | The grey hint is dropped; every wrapped line is kept; SGR and OSC controls are stripped | `test_prompt_draft.py` — hint-only, hint beside text, wrapped draft, no prompt line, controls |
| `hold: null` and no session | `hold: null` is `CF101`; `--clear-draft` with no session is `CF102` | `test_should_refuse_cf101_when_hold_is_null`, `test_should_refuse_cf102_when_clear_draft_names_an_agent_with_no_session` |
| C30 landing | `ended` is `{agent_id, reason, at}`; the schema test validates the answer; the CLI prints display names from `agents` and keeps the terminal sentence last | `test_should_validate_the_status_data_against_the_published_schema`, `test_should_list_five_ended_agents_with_their_own_reason_when_the_stop_is_finished`, `test_should_list_no_ended_agent_when_the_record_is_not_a_factory_stop` |
| AC1 | A populated previous plan adds a Story with no row; a real `3-2 → 3-3` move names both lists; an equal-count plan change still marks the new Story | `test_should_write_no_dependency_problem_when_a_new_story_lists_its_depends_on`, `test_should_write_the_previous_list_when_an_existing_story_moves_a_dependency`, `test_should_mark_a_new_story_when_the_plan_count_does_not_change` |
| AC3 | Five Agents and a restart-mode reason; ended lines print display names; a restart record lists none | five-Agent and mode tests in `test_get_status_usecase.py`; the printer test in `test_runner_commands.py` |
| AC4 stop in flight | The refusal asserts no key and no record | `test_should_refuse_cf302_when_a_stop_is_in_flight` |
| Board | `board_is_missing` needs the ProjectV2 phrase or a project-scoped 404; an acked notice re-issues after the board returns and stays absent only until the next real sync | `test_board.py` table, `test_should_write_one_new_notice_when_the_board_returns_and_then_disappears_again`, `test_should_key_the_notice_by_the_configured_project_when_it_is_not_three` |
| Fakes | Both fake stores raise `CF104` on a repeated id with different content | the same-field and different-field tests through `FakeRecords` |
| UAT | The label is NOT RUN (drivable, unscheduled) with Control PARTIAL; scenario 1 names Story `9-98`; scenario 2 compares line numbers | `TC-9.9-01` and `tests/uat/test-plan.md` |

**Gates on round 1:** `ruff format --check` 1151 files already formatted; `ruff check` All checks
passed; `pytest` **6663 passed, 0 failed** (6 min 32 s); `node --test` 37 pass, 0 fail.

## Fix round 2

| Row | Fix | Test |
| --- | --- | --- |
| Draft capture (high) | `prompt_line_text` stops at the closing box rule and drops the footer; an empty real prompt returns `""`, so the use case writes `(empty prompt line)` | `test_should_stop_at_the_closing_rule_and_drop_the_footer_when_the_real_box_is_read`, `test_should_answer_empty_when_the_real_box_holds_no_draft` |
| Long draft | A capture with no top rule is a visible tail and starts with one `earlier lines omitted`; `Escape`/`C-u` still clear the whole draft | `test_should_mark_the_visible_tail_once_when_a_long_draft_loses_its_head` |
| Retried stop | A `control.stop` with no live session keeps a finished stop record and its `ended` steps | `test_should_keep_the_finished_stop_record_when_a_retry_finds_no_live_session` |
| Board 404 | `board_is_missing` matches the adapter's `gh project: HTTP 404: Not Found` and no other 404 | `test_board.py` table, `test_should_write_one_notice_when_github_answers_a_project_404` |
| Held ended Agent | The hold row and the ended row merge into one `agents` entry with its display name | `test_should_list_a_held_ended_agent_once_with_its_display_name` |
| AC2 frozen clock | The second sync runs one minute later and still writes one notice | `test_should_write_no_second_notice_on_the_next_sync` |
| C30 record | The proposal says C30 was the leader's autonomous decision of 2026-12-05 in the `.md` and the `.html` | the proposal text |
| Untested `term_at` guard | A `DONE` step with no `term_at` answers `ended == []` and adds no Agent row | `test_should_list_no_ended_agent_when_a_done_step_was_never_terminated` |
| Display-name fault | An unreadable Term Set keeps the fixed id in the ended row and adds no error | `test_should_name_the_fixed_id_when_the_term_set_cannot_read_for_ended_agents` |
| Spec and UAT | The Gate block is 6670; the UAT label is NOT RUN (drivable, unscheduled) with Control PARTIAL | this record and `TC-9.9-01` |

**Gates on round 2:** `ruff format --check` 1151 files already formatted; `ruff check` All checks
passed; `pytest` **6670 passed, 0 failed** (6 min 28 s); `node --test` 37 pass, 0 fail.

## Fix round 3

| Row | Fix | Test |
| --- | --- | --- |
| Tail marker on real panes (high) | A full box with its top rule directly above the marker and a tall tail records `earlier lines omitted`; a normal box does not | `test_should_mark_the_visible_tail_once_when_a_long_draft_loses_its_head` with the real top rule |
| Pasted rule line | The last rule-only line is the box edge; an earlier U+2500 line stays in the draft | `test_should_keep_a_pasted_rule_line_when_the_box_edge_is_later` |
| 404 scope | Only `board_read` raises `_BoardMissing`; a project write 404 keeps its health problem and asks for no board | `test_should_write_no_board_notice_when_a_board_write_answers_a_project_404` |
| `ProjectV2Item` prefix | The GraphQL alternative ends at `projectv2\b` | `test_board.py` `ProjectV2Item` row |
| First no-session stop | A first `stop` with no session saves the finished record and answers `stopped` | `test_should_record_a_finished_stop_when_no_session_runs` and the controller stop answer |
| Clause 29 badge | The badge reads `leader, autonomous 2026-12-05` | the proposal |
| Held-ended evidence | The held case asserts the `ended` entry as well as the single `agents` row | `test_should_list_a_held_ended_agent_once_with_its_display_name` |
| Regenerated catalog | Clause 31's `_api.json` change is rendered into `agent_command_catalog.py` | `test_agent_command_catalog.py` |

**Gates on round 3:** `ruff format --check` 1151 files already formatted; `ruff check` All checks
passed; `pytest` **6673 passed, 0 failed** (6 min 33 s); `node --test` 37 pass, 0 fail.
