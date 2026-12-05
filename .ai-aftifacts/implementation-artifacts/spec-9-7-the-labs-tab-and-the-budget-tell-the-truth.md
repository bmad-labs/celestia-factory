---
id: '9.7'
title: 'The Labs tab and the budget tell the truth'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '8cfd5fe4'
---

# 9.7 The Labs tab and the budget tell the truth

Source: `epics.md:2374-2401`. Requirements: FR-45, NFR-3. Capability: CAP-7
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:102-118`). Decisions: D7, D8, D9, D19; AD-13;
RD-3, RD-5; G1-G5.

As the User,
I want the Labs tab to show the run and the budget total to count each reading once,
So that the screen and `status` match the records (FR-45, NFR-3).

## Story

The CLI's `open_view` remembered the placeholder pane in `self._placeholders` (`tmux_cli_api.py:40`),
and the runner's first Lab launch is another process, so `%5` kept printing "No Lab runs yet." while
`%6` was the Dev Agent (D7). Every stop closed its pane, and a crash closed its window, so the tab lost
the session's last words (D8). The meter's first sighting of a session started at `$0` whatever the
reading's day, so an old file counted in full, and its Role came from the live registry only (D9).
The status line printed four fields and no Role, model, effort or subagent count (D19).

The placeholder now carries a tmux pane option, and the runner lists the server's panes by that option
and kills them before the first Lab Agent's pane opens. A pane is created with `remain-on-exit on`, so
an ended session keeps it; the runner respawns it with `session ended <reason> at <time>` as its last
line, and only a destroyed Lab closes it (G3, G4). A first-seen reading written before today starts its
baseline at itself; its Role comes from its `sessions.jsonl` line (G5). The status line reads
`<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>`: Role and model
from the registry and the `session.started` record, effort from the input's `effort.level` or that
record, and the subagent count from the input when it carries one, else from the transcript's starts
without a matching result (G1, G2).

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | `open_view` made the placeholder pane in the CLI process | the runner finds it by its pane option and kills it, and the tab shows one pane per Agent | `epics.md:2382-2385` |
| 2 | a session ends | its pane stays with `session ended <reason> at <time>` as the last line | `epics.md:2387-2388` |
| 3 | a Lab is destroyed | its sessions end and its panes close | `epics.md:2390-2391` |
| 4 | a meter file from an earlier day for an unseen session | it adds $0 to today, and its Role comes from its `sessions.jsonl` line | `epics.md:2393-2394` |
| 5 | a new session today | its whole cost counts today | `epics.md:2396-2397` |
| 6 | any Factory Agent session | its status line reads `<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>`, with `0 sub` shown | `epics.md:2399-2401` |

## AC to test

| AC | Test |
| --- | --- |
| 9.7-1 | `shared/api/impl/test_tmux_cli_api.py` — `test_should_kill_the_placeholder_pane_opened_by_another_instance_when_the_first_lab_agent_opens`, `test_should_mark_the_empty_tabs_pane_with_its_option_when_the_placeholder_opens`; `modules/sessions/commands/handlers/test_launch_session_handler.py` — `test_should_kill_the_placeholder_pane_when_the_first_lab_agent_opens` |
| 9.7-2 | `shared/domain/rules/test_pane_end_line.py` (every `EndReason`); `modules/sessions/usecases/test_advance_stop_usecase.py` — `test_should_keep_the_pane_and_print_the_end_line_when_a_session_ends`; `test_refresh_session_status_usecase.py` — `test_should_record_a_crash_and_resume_when_the_pane_is_dead` |
| 9.7-3 | `test_advance_stop_usecase.py` — `test_should_close_the_panes_when_the_lab_is_destroyed` |
| 9.7-4 | `modules/metering/usecases/test_sum_meters_usecase.py` — `test_should_add_zero_to_today_when_a_first_seen_session_has_a_reading_from_an_earlier_day` |
| 9.7-5 | `test_sum_meters_usecase.py` — `test_should_count_the_whole_cost_when_a_new_session_starts_today` |
| 9.7-6 | `modules/metering/usecases/test_write_meter_reading_usecase.py` — `test_should_print_role_model_effort_and_zero_sub_when_the_line_renders`; `apps/test_statusline_app.py` — `test_should_print_the_line_and_write_the_reading_when_the_status_line_document_arrives`, `test_should_print_one_sub_when_the_transcript_holds_a_subagent_start_without_its_result`; `shared/domain/rules/test_status_line.py` — `test_should_read_the_effort_level_when_the_status_line_reports_one` |

## Implementation Notes

- **Q2 (G1).** No live capture was taken this session: the leader's decision keeps the VM off and puts
  the capture on the next court run. The Claude Code 2.1.308 reference documents `effort.level` from
  2.1.119 and no subagent count in the main status-line input, so the input path reads `effort.level`
  and the transcript path counts starts without a result. TC-9.7-01 records the rendered line and the
  session's `meter/<id>.json` on that run, so the assumption is measured there.
- **Pane option (G3).** `open_placeholder` sets `@celestia-placeholder 1` on its pane and keeps the
  in-memory map as the opener's own fallback; `placeholders()` lists the server, so the runner's
  process sees what the CLI made. The handler kills those panes when a Lab Agent launches.
- **Keep and respawn (G3, G4).** `new_window` and `open_placeholder` set `remain-on-exit on` for the
  window, so the pane outlives `claude`. `print_pane_end` respawns it as
  `printf '%s\n' '<line>'; exec sleep 86400`, keeping the pane id; a missing pane answers `False`.
  `AdvanceStopUseCase` keeps every reason but `lab-destroyed`; the crash path in
  `RefreshSessionStatusUseCase` keeps its pane and prints the line instead of `kill_window`.
- **Meter (G5, RD-3).** `_baseline` starts a first-seen old reading at itself and counts a first-seen
  today reading in full; `_role` reads the registry, then the newest `session.started` line, then the
  old baseline. No reading file is deleted or reset.
- **Status line (D19).** `Role` uses the PRD Glossary title (`shared/domain/rules/role_title.py`), the
  model and the start transcript come from the newest `session.started` record, effort prefers the
  input's `effort.level`, and a missing or unreadable transcript prints `0 sub`. `StatusLinePresenter`
  prints `—` only for a value the session never gave.

## Verification

Branch `feat/9-7-labs-tab-budget-truth`, from `main` at `8cfd5fe4`.

**Red before the fix.** The first failing test
`test_should_add_zero_to_today_when_a_first_seen_session_has_a_reading_from_an_earlier_day` failed
against the pre-change `sum_meters_usecase.py`:

```text
assert 105.59 == 0.76
1 failed, 27 deselected in 0.18s
```

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6560 passed, 0 failed** (6 min 15 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.7-1 | PASS — the option is set on the placeholder; a second instance lists and kills it; the handler kills it before the Launcher's `new-session` |
| 9.7-2 | PASS — every `EndReason` renders the line; a stop keeps the pane and prints `session ended stop at 2026-11-02T09:00:11Z`; a crash keeps its pane |
| 9.7-3 | PASS — `lab-destroyed` kills the pane and prints no line |
| 9.7-4 | PASS — the old reading adds `$0.00` and its Role is `dev` from its `sessions.jsonl` line |
| 9.7-5 | PASS — a session first seen today counts its whole cost |
| 9.7-6 | PASS — `Albedo · Dev Agent · claude-sonnet-5-5 high · 0 sub · $3.41 · ctx 22 · 5h 37.5`; a transcript start without a result prints `1 sub` |

**UAT:** `TC-9.7-01` is `NOT RUN` (drivable, unscheduled). It needs one Lab turn and a `lab-destroy`
request; no VM and no `tests/uat/run/` folder was used.

**Not proven:** the live status-line input on 2.1.308 (Q2), a real tmux 3.x `set-option -p` on
`factory-lab`, and a live court's pane shape after the first Lab launch.

## Fix round 1

| Row | Fix | Test |
| --- | --- | --- |
| Pane identity | Every Agent pane carries a checked `-p @celestia-session <session_id>`; a launch kills the panes of its own session before spawning; `lab-destroy` closes every pane whose option names one of the Lab's Agents, ended ones included | `test_tmux_cli_api.py` — `test_should_raise_cf999_when_tmux_refuses_the_session_option`, `test_should_list_each_pane_with_its_session_option_when_the_session_runs`; `test_launch_session_handler.py` — `test_should_keep_one_pane_per_agent_when_a_session_relaunches[relaunch,crash-resume,runtime-restart]`; `test_runner_app.py` — `test_should_keep_one_pane_when_a_crash_resumes_the_session`; `test_advance_stop_usecase.py` — the two destroy tests |
| `story-end` line | The tick prints the end line when an earlier process wrote the record; the line uses the record's own reason and time | `test_refresh_session_status_usecase.py` — `test_should_print_the_story_end_line_when_an_agents_own_process_recorded_the_end` |
| `story-end` via the real tick | The advance-stop keep test is parametrized over every reason but `lab-destroyed` | `test_advance_stop_usecase.py` — `test_should_keep_the_pane_and_print_the_end_line_when_a_session_ends[...]` |
| Meter | An unregistered first-seen session of today counts in full and reads its Role from `sessions.jsonl` | `test_sum_meters_usecase.py` — `test_should_count_the_whole_cost_and_read_the_role_when_a_new_session_starts_today_unregistered` |
| Stale pane id | `print_pane_end` writes only a pane whose session option matches; a `%n` reused after a tmux restart is left alone | `test_tmux_cli_api.py` — `test_should_not_respawn_a_stale_pane_id_that_now_names_another_session` |
| Subagent count | A start older than the 512 KB tail reads the whole file; a start from an earlier turn is not running, and a killed mid-subagent run reads zero once its resumed turn ends | `test_claude_transcript_api.py` — `test_should_count_a_start_older_than_the_tail_when_the_tail_is_truncated`; `test_running_subagents.py` — `test_should_not_count_a_start_from_an_earlier_turn_when_a_new_prompt_follows` |
| Option read | The exact `list-panes -F` argv is pinned for the placeholder and the session option | `test_tmux_cli_api.py` — the two-instance placeholder test, `test_should_list_each_pane_with_its_session_option_when_the_session_runs` |
| Model precedence | The launch Profile's model wins over a differing input (AD-1) | `test_write_meter_reading_usecase.py` — `test_should_print_the_launch_models_name_when_the_input_names_another` |
| Role title map | One map, shared by the GitHub header and the status line | `test_role_title.py` — `test_should_share_one_role_title_map_when_a_github_body_names_a_role` |
| UAT case | Scenario 3 checks every Lab session's pane by option; the spend check is a delta and the ended session's cost; the trailing spaces are back | the case file |

**Gates:** `ruff format --check` 1151 files already formatted; `ruff check` All checks passed;
`pytest` **6581 passed, 0 failed**; `node --test` 37 pass, 0 fail.

## Fix round 2

| Row | Fix | Test |
| --- | --- | --- |
| Option write failure | The option is written before the placeholder drop; a refused write kills the new pane and re-raises | `test_tmux_cli_api.py` — `test_should_raise_cf999_when_tmux_refuses_the_session_option` asserts `kill-pane -t %7` |
| Old panes | A pane with no option is matched by `#{pane_pid}` against the recorded pid in the end line, the relaunch and the destroy; it takes the option on the next write | `test_tmux_cli_api.py` — the two untagged-pane tests; `test_launch_session_handler.py` — `test_should_replace_an_untagged_pane_when_the_registry_pid_matches_it`; `test_advance_stop_usecase.py` — the `%11` untagged Validator pane in `test_should_close_the_panes_when_the_lab_is_destroyed` |
| Crash-resume test | The fake models a live session with one dead pane; pane replacement is now what the test observes | `test_runner_app.py` — `test_should_keep_one_pane_when_a_crash_resumes_the_session` (`panes == 2`, `session_of == {"%2": DEAD_SESSION}`) |
| Failed pane list | A failed list refuses the launch instead of tagging a second pane; the old pane is killed only after the new one lives | `test_launch_session_handler.py` — `test_should_refuse_the_launch_when_the_session_panes_do_not_list`, `test_should_keep_the_old_pane_when_the_relaunch_never_lives` |
| Destroy record read | `_lab_session_ids` guards each log read; the missing-entry destroy keeps the tick alive | `test_advance_stop_usecase.py` — `test_should_close_the_lab_panes_when_the_registry_entry_is_gone`, `test_should_finish_the_step_and_warn_when_a_destroyed_labs_pane_cannot_close` |
| Subagent count | A mid-turn prompt or a system reminder leaves a running start; only a turn end clears it | `test_running_subagents.py` — `test_should_keep_a_running_subagent_when_the_user_types_mid_turn`, `test_should_keep_a_running_subagent_when_a_system_reminder_arrives`, `test_should_not_count_a_start_when_the_turn_ended_without_a_tool_call` |
| Model precedence | `status-line.md`: the input's model wins, else `session.started` | `test_write_meter_reading_usecase.py` — `test_should_print_the_input_model_when_the_record_names_another` |
| UAT | Scenario 3 waits on the Lab panes and checks them by option; scenario 4 seeds an `operations-director` reading, asserts the meter baseline and a sub-dollar delta, and checks `by_role["operations-director"] == 0` | the case file |
| Record time | The end line uses the record's own time in both writers | `test_refresh_session_status_usecase.py` — the story-end test at a clock three minutes later; `test_advance_stop_usecase.py` — `test_should_finish_the_step_when_another_tick_already_recorded_that_end` |
| Destroy step reason | The destroy branch follows the step's reason, not an earlier `crash` record | `test_advance_stop_usecase.py` — `test_should_close_the_lab_panes_when_an_earlier_record_says_crash` |
| C27 note | The proposal records C27 as the leader's autonomous decision on 2026-12-05, outside the 2026-12-04 answers | the proposal's C27 bullet |

**Gates:** `ruff format --check` 1151 files already formatted; `ruff check` All checks passed;
`pytest` **6590 passed, 0 failed**; `node --test` 37 pass, 0 fail.

## Fix round 3

| Row | Fix | Test |
| --- | --- | --- |
| Recycled pane id | The destroy sweeps by option or recorded pid and never kills a bare recorded id; a `%n` reused by another Agent stays open | `test_advance_stop_usecase.py` — `test_should_not_close_a_recycled_pane_id_owned_by_another_agent`; the destroy test no longer expects `@9` |
| Old pane timing | The old pane is killed only after the registry and start-record commit, so a failed commit keeps it beside the new pane | `test_launch_session_handler.py` — `test_should_keep_the_old_pane_when_the_new_session_cannot_be_registered`; the `CF999` test |
| Killed resume count | The rule's docstring and the spec agree: a killed mid-subagent run reads zero once its resumed turn ends | `test_running_subagents.py` — `test_should_not_count_a_killed_resume_subagent_after_its_turn_ends` |
| Design rows | `tmux.md` Open, Find and Close rows state the implemented option order, the three-field find format and the option-or-pid close rule; C27 has an amendment note | the design rows and the proposal note |
| C27 record | The proposal's status, count and handoff name C1–C26 as the User's 2026-12-04 answers and C27 as the leader's 2026-12-05 decision | the proposal header, §3 and §5 |
| UAT | Scenario 4 waits on the `operations-director` zero row in `budget.json`, not the meter baseline | the case file |

**Gates:** `ruff format --check` 1151 files already formatted; `ruff check` All checks passed;
`pytest` **6593 passed, 0 failed**; `node --test` 37 pass, 0 fail.
