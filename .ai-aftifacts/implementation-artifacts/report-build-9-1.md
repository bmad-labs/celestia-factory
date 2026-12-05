# Build report — Story 9.1

Story: 9.1 A stop notice ends with its session (`epics.md:2218-2244`; CAP-1; FR-36, NFR-4; AD-1,
AD-10; RD-4). Plan: `plan-9-1.md`. Branch `feat/9-1-stop-notice-session`, from `main` at
`592cef8b91b9ce5d316ae937c3a3e906ea169a78`.

## Commit

One commit: `5b0b1067` (`feat(9-1): end a stop notice with its session`). No `Co-Authored-By`.

## Files

- `runtime/celestia/shared/domain/rules/inbox.py` — `notice` takes an optional `session_id`;
  `latest_session_start` and `is_stale_shutdown` are the two pure rules.
- `runtime/celestia/modules/talk/models/requests/read_inbox_request.py` — carries `Caller.session_id`.
- `runtime/celestia/modules/talk/usecases/read_inbox_usecase.py` — hides a stale shutdown notice and
  acks every unacked item in the same write.
- `runtime/celestia/modules/control/usecases/notices.py`, `stop_factory_usecase.py` — the stop notice
  names its session.
- `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py`,
  `restart_on_signal_usecase.py`, `stop_session_usecase.py` — every other shutdown notice names its
  session.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py` — reads `labs.jsonl`, relaunches
  every open Lab's App Validator through `relaunch_command`, keeps its Lab display name, and opens health
  problem `labs` without refusing the start when the file does not read.
- `runtime/celestia/apps/runner_app.py`, `test_control_controller.py`, start tests — wire the record
  repository.
- `runtime/celestia/shared/domain/rules/holdout_path.py`,
  `runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py` —
  `strip_exclude_pathspecs` before `is_holdout` for `Bash`.
- Tests: `test_inbox.py`, `test_read_inbox_usecase.py`, `test_stop_factory_usecase.py`,
  `test_restart_on_signal_usecase.py`, `test_epic_restart_usecase.py`, `test_stop_session_usecase.py`,
  `test_start_factory_usecase.py`, `test_holdout_path.py`, `test_check_tool_use_usecase.py`.
- `spec-9-1-a-stop-notice-ends-with-its-session.md`, `TC-9.1-01-a-stop-notice-ends-with-its-session.md`,
  one `test-plan.md` row.

## Gates

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1141 files already formatted |
| 2 `ruff check` | All checks passed |
| 3 `pytest` | 6380 passed, 0 failed (6 min 37 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Red before the fix: the first inbox test failed with
`TypeError: ReadInboxRequest.__init__() got an unexpected keyword argument 'session_id'`.

## Blockers

None. UAT `TC-9.1-01` is `NOT RUN` (drivable, unscheduled); no VM and no `tests/uat/run/` folder was used.
The live court's stop/start timing and the live Agent turn that accepts the next item remain unproven.

## Fix round 1

Commit `aae3160b` on top of `5b0b1067`. Every row has a test that turns red on its revert.

| Row | Fix | Test |
| --- | --- | --- |
| U1 | `_last_session_id` reads the newest `session.started` from `record_source("sessions")` when the stop removed the registry entry; `relaunch_command` resumes only when the transcript exists | `test_should_resume_the_validators_last_session_when_the_registry_entry_is_gone_after_a_stop` |
| U2 | a missing `work/<lab>/validator` opens `lab-worktree:<lab>` and skips that Lab; no missing cwd reaches tmux | `test_should_skip_the_lab_and_open_one_problem_when_its_worktree_is_gone` |
| U3 | `ReadInboxRequest.of` binding proved through `TalkController.agent_inbox` with a seeded session log | `test_should_hide_the_old_notice_when_the_caller_binds_a_resumed_session` |
| U4 | an older `story-dispatch` is returned and acked while the old notice is hidden | `test_should_return_an_older_non_notice_item_when_the_session_resumes` |
| U5 | a Lab-loop `FactoryError` is wrapped with the Agents already running | `test_should_name_the_agents_already_running_when_a_lab_validator_is_refused` |
| U6 | a clean read removes `labs`; a successful launch removes `lab-worktree:<lab>` | `test_should_clear_the_labs_health_row_when_the_file_reads_again` |
| U7 | the raw `labs.jsonl` is checked for a line the store would skip; a torn line opens `labs` | `test_should_open_the_labs_problem_when_the_real_reader_skips_a_torn_line` |
| U8 | no transcript starts a fresh Validator, never a dead `--resume` | `test_should_start_the_app_validator_fresh_when_its_transcript_is_gone` |
| U9 | `EXCLUDE_MAGIC` strips `:(exclude,glob)`, `:(top,exclude)` and every magic list holding `exclude` | `test_holdout_path.py` combined cases and `test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_when_the_magic_is_combined` |
| U10 | guarded session read; UAT resumed-id and AC-5 scenarios; two open Labs; held lock | `test_should_show_the_item_when_the_session_log_does_not_read`, `test_should_launch_every_open_labs_validator_when_two_labs_are_open`, `test_should_keep_the_validator_when_its_lock_is_held_without_a_listing`, `TC-9.1-01` scenarios 2-4 |

None refused.

Gates after the fix:

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1141 files already formatted |
| 2 `ruff check` | All checks passed |
| 3 `pytest` | 6394 passed, 0 failed (6 min 28 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Blockers: none. UAT `TC-9.1-01` stays `NOT RUN` (drivable, unscheduled); no VM and no
`tests/uat/run/` folder was used.

## Fix round 2

Commit `e1f181a7` on top of `aae3160b`. Every row has a test that turns red on its revert.

| Row | Fix | Test |
| --- | --- | --- |
| Per-Lab isolation | the live/lock check and launch sit in one `try`; a refusal or unreadable lock opens `lab-launch:<lab>` and the next Lab runs, so `_hold_awake` and "Agents running" follow | `test_should_continue_to_the_next_lab_when_one_validator_is_refused`, `test_should_continue_to_the_next_lab_when_one_lock_cannot_be_read` |
| Torn `labs.jsonl` | raw bytes are parsed line by line; a torn line opens `labs` and only whole records launch; a torn `lab.destroyed` removes its Lab; the message says what was started | `test_should_launch_only_the_labs_read_whole_when_a_created_line_is_torn`, `test_should_not_revive_a_destroyed_lab_when_its_line_is_torn`, `test_should_open_the_labs_problem_when_a_real_line_lacks_its_envelope` |
| Damaged sessions log | a torn or invalid line opens `sessions:<agent>` and starts fresh, never an older id; a clean read clears the row | `test_should_start_fresh_and_open_one_problem_when_the_sessions_log_is_damaged` |
| Newest start | two starts, the later id is resumed | `test_should_resume_the_validators_last_session_when_the_registry_entry_is_gone_after_a_stop` |
| False health message | the torn message names the whole Labs started, or that none could be trusted | the torn tests above |
| No registry entry | the resumed id still passes the live listing and the held lock | `test_should_skip_the_resumed_validator_when_its_lock_is_held_and_the_registry_is_gone`, `test_should_skip_the_resumed_validator_when_it_is_listed_live_and_the_registry_is_gone` |
| Lows | `:(attr:exclude)` stays, a nested-shell exclude is stripped, an empty folder is no worktree, stale `lab-worktree`/`lab-launch` rows clear on live, held and closed | `test_holdout_path.py` attr and nested cases, `test_should_deny_a_bash_command_that_names_an_exclude_attribute`, nested allow, `test_should_skip_an_empty_validator_folder_when_it_is_not_a_worktree`, `test_should_clear_the_lab_rows_when_the_lab_is_closed`, live test |
| Blind high | a torn multi-byte line is bytes, not a `UnicodeDecodeError` | `test_should_treat_a_torn_multi_byte_line_as_torn_instead_of_crashing` |

Gates after the fix:

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1141 files already formatted |
| 2 `ruff check` | All checks passed |
| 3 `pytest` | 6407 passed, 0 failed (6 min 19 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Blockers: none. UAT `TC-9.1-01` stays `NOT RUN`; no VM and no `tests/uat/run/` folder was used.

## Fix round 3

Commit `11569dad` on top of `e1f181a7`. Every row has a test that turns red on its revert.

| Row | Fix | Test |
| --- | --- | --- |
| Torn-line scope | a tear before `kind` is an unknown tail, not all-Lab unknown: complete records are trusted and the readable Lab launches | `test_should_launch_a_whole_lab_beside_a_kind_less_torn_tail` |
| `sessions:<agent>` row | `_last_session_id` runs on every start, so a clean log clears the row whether the Validator is resumed or fresh; a closed Lab clears it too | `test_should_clear_the_sessions_problem_when_a_later_start_reads_the_log`, `test_should_clear_the_lab_rows_when_the_lab_is_closed` |
| Live worktree row | the live/lock path clears `lab-worktree:<lab>` only when `work/<lab>/validator` is a worktree again | `test_should_keep_a_live_app_validator_when_the_lab_is_open`, `test_should_clear_the_lab_worktree_row_when_a_live_validator_has_its_worktree` |
| `labs` message | worded from the launches that happened, or states no Lab is open | `test_should_say_no_validator_started_when_a_torn_line_is_beside_a_missing_worktree` |
| `:^` magic | `:!` and `:^` are both stripped | caret case in `test_holdout_path.py`, `test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_with_the_caret_magic` |

Gates after the fix:

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1141 files already formatted |
| 2 `ruff check` | All checks passed |
| 3 `pytest` | 6413 passed, 0 failed (7 min 30 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Blockers: none. UAT `TC-9.1-01` stays `NOT RUN`; no VM and no `tests/uat/run/` folder was used.
