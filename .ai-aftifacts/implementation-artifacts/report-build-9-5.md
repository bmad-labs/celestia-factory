# Build report — Story 9.5: No work waits on an Agent that cannot take it

Branch `feat/9-5-no-work-waits`, from `main` at `c1b09141`. Plan: `plan-9-5.md`. Story record:
`spec-9-5-no-work-waits-on-an-agent-that-cannot-take-it.md`.

## Files

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/rules/health_digest.py` | `blocked_sessions`, `unanswered_help_requests`, `hung_sessions`, `problems_in`; G1's `stuck-lab` / `blocked-session` / `hung-session` / `health-problem` mapping; no signal |
| `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py` | Agent rows every loop; an early `health.digest` only when a row is new; transcript mtime, oldest child and `busy_no_progress_min` read here |
| `runtime/celestia/apps/runner_app.py` | Passes `config_repository` and `ClaudeTranscriptRepository` |
| `runtime/celestia/shared/domain/rules/contacts_seed.py` | `lab_lists`: each Lab member ↔ the other and the DM |
| `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` | `lab-create` tops up `contacts.json`, adds only missing entries, keeps an existing list whole |
| `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py` | Comment only: a busy Agent is reported by the digest, no rung added |
| `skills/factory-po/SKILL.md`, `skills/factory-delivery-manager/SKILL.md`, `skills/factory-review-lead/SKILL.md` | Ask for an in-Epic Plan PR review, merge on the verdict, answer with one `celestia review verdict`; no timed recheck |
| `runtime/celestia/utils/error_codes.py` | CF610 message brought to the design's clause 22 text, a pre-existing `main` break |
| Tests | `test_health_digest.py`, `test_run_health_digest_usecase.py`, `test_contacts_seed.py`, `test_execute_request_usecase.py`, new `test_plan_review_request.py` |
| UAT | `TC-9.5-01` and its `test-plan.md` row, `NOT RUN` |

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1138 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6225 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Notes

- **Red first.** The new pure tests failed at collection on the missing `BLOCKED_SESSION` import; the
  behaviour tests then failed before the rule and cadence changes.
- **G4 deferred.** The failed wake rung from `2026-12-05-01` stays a wake-ladder follow-up; the busy row
  keeps the AC's `busy` status.
- **Pre-existing break.** `c1b09141` changed the CF610 design row only. The runtime message was corrected
  in the same line set `feat/9-4` holds, so the pytest gate could pass.
- **Not run.** No guest VM and no `tests/uat/run/` folder; the UAT case is drivable but unscheduled.

## Fix round 1

Base `8bd64c25`; triage `triage-9-5-r1.md`. Every row has a test that fails when its fix is reverted.

| Row | Fix | New or changed test |
| --- | --- | --- |
| W1 | `blocked_sessions` reads `BLOCKED` and keeps `WAITING` for old registries | `test_should_report_a_waiting_agent_when_the_refresh_maps_it_to_blocked` builds the status through `verdict_for` |
| W2 | An early digest names `health-early`; the 15-minute gate reads `last_scheduled_digest`; a non-due pass re-checks only the Agent rows before re-iteming | `test_should_keep_the_fifteen_minute_clock_on_the_last_scheduled_digest_after_an_early_write`; `test_should_not_re_item_a_healed_acked_agent_row_on_a_non_due_pass`; `test_should_name_an_early_pass_so_it_never_becomes_the_fifteen_minute_clock` |
| W3 | The PO asks with a `message` or `help` item; the Review Lead answers the asker; the verdict still goes to the DM | `test_plan_review_request.py` |
| W4 | A blocked Agent writes the row and one DM `health` item | `test_should_write_one_blocked_session_row_and_one_dm_item_when_an_agent_is_blocked` |
| W5 | The help log is wired into `_agent_rows` | `test_should_report_a_help_request_to_an_absent_helper_when_the_loop_runs` |
| W6 | No-progress measures `ClockApi.awake_since`, not wall time | `test_should_count_awake_time_when_the_mac_slept_through_the_progress_window` |
| W7 | The window starts no earlier than `session.started_at` | `test_should_start_the_progress_window_at_the_session_start_when_it_was_just_relaunched` |
| W8 | The help problem key holds the helper and the request id | `test_should_keep_two_help_requests_to_one_gone_helper_as_two_problems` (also asserts `dedupe` keeps two) |
| W9 | Two children prove the oldest is named | `test_should_name_the_oldest_of_two_child_commands_when_a_busy_agent_stalls` |
| W10 | Skill text moved to `### The Plan PR`; the UAT case belongs to the case owner | `test_plan_review_request.py` reads `### The Plan PR` |
| W11 | `lab_lists(lab_id)`; the `_add_lab_contacts` docstring says how a failed write is repaired | `test_contacts_seed.py` calls the one-argument form |

**Gates (fix round 1):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1138 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6245 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

The delivery suite (`test_execute_request_usecase.py`) ran 263 passed. No UAT run was made; `TC-9.5-01`
stays `NOT RUN`.

## Fix round 2

Base `90d8138d`; triage `triage-9-5-r2.md`. Every row has a test that fails when its fix is reverted.

| Row | Fix | New or changed test |
| --- | --- | --- |
| Z1 | `new` for a non-due pass is computed from the Agent rows alone; the carried digest rows are written but not itemed again | `test_should_item_only_the_new_agent_row_when_an_acked_scheduled_row_still_rides_the_digest` |
| Z2 | The PO asks the Review Lead with `SendMessage`; the text says a PO `help-request open` starts at the DM | `test_should_address_the_review_request_to_the_review_lead_not_the_delivery_manager` |
| Z3 | The Review Lead answers a `help` item with `celestia help-request reply`, otherwise `SendMessage` | `test_plan_review_request.py` |
| Z4 | A `blocked-session` or `hung-session` row needs a live registry entry | `test_should_skip_a_blocked_entry_whose_session_is_no_longer_live`; `test_should_skip_a_busy_entry_whose_session_is_no_longer_live` |
| Z5 | AC2 and AC6 have non-due passes | `test_should_write_the_blocked_session_row_on_a_non_due_pass`; `test_should_write_the_help_request_row_on_a_non_due_pass` |
| Z6 | `ProcessApi.children` sorts by `ps -o lstart`, oldest first; `_oldest_child` takes the first | `test_should_list_the_oldest_child_first_when_start_time_disagrees_with_pid_order`; the two-child use-case test |
| Z7 | The DM skill names `blocked-session` and `hung-session` | `test_health_digest_skill.py` params |
| Z8 | Accepted; no change | — |

**Gates (fix round 2):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1138 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6257 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

The delivery suite (`test_execute_request_usecase.py`) ran 263 passed. No UAT run was made; `TC-9.5-01`
stays `NOT RUN`.

## Fix round 3

Base `c466acc2`; reports `review-verification-gap-finder-r3-s9-5.md` and
`review-edge-cases-hunter-r3-s9-5.md`. Every row has a test that fails when its fix is reverted.

| Row | Fix | New or changed test |
| --- | --- | --- |
| AA1 | The two non-due tests now assert `request_id` starts `runner:health-early:` and `checks.asked == []` | `test_should_write_the_blocked_session_row_on_a_non_due_pass`; `test_should_write_the_help_request_row_on_a_non_due_pass` |
| AA2 | The PO text has one exact `SendMessage` sentence; the refused `help-request open` leg may appear only in the warning | `test_should_not_readmit_the_help_request_leg_when_the_po_reads_the_plan_section`; the Fix Stories counterpart |
| AA3 | Carried the corrected `TC-9.5-01` and test-plan row from `63d7a225`; the Story record says `NOT RUN` with the corrected case and `PARTIAL` gate | No code test; the case and plan row are the artifact |
| AA4 | An unacked `message` item whose registry Agent has no live session is one `health-problem` row, keyed by Agent and item | `test_should_report_a_message_item_when_its_agent_has_no_live_session` |
| AA5 | Children sort by `ps -o etime=` elapsed seconds, not localized `lstart` | `test_should_list_the_oldest_child_first_when_elapsed_time_disagrees_with_pid_order`; `test_should_read_a_days_elapsed_time_without_a_locale` |
| AA6 | `new_problems` uses `still_held` alone; the non-due Agent tuple is deduped | `test_should_not_re_item_a_problem_an_older_digest_still_holds_when_the_newest_dropped_it`; `test_should_name_a_duplicate_agent_once_when_a_non_due_pass_items_it` |
| AA7 | The Review Lead text test pins the help-item condition | `test_plan_review_request.py` |

**Gates (fix round 3):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1138 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6263 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

The delivery suite (`test_execute_request_usecase.py`) ran 263 passed. No UAT run was made; the corrected
`TC-9.5-01` stays `NOT RUN`.
