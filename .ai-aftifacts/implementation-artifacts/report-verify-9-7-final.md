# Verify report — Story 9.7, final confirmation

Story: 9.7 The Labs tab and the budget tell the truth (`epics.md:2374-2401`; CAP-7
`SPEC.md:102-118`; D7, D8, D9, D19; FR-45, NFR-3; AD-13; RD-3, RD-5; G1-G5). Branch
`feat/9-7-labs-tab-budget-truth`, head `94d15da7`, base `main` at `8cfd5fe4`. Round-2 fix:
`94d15da7`. Verifier `verifier-9-7`, independent of the builder.

**Verdict: PASS. Safe to merge.** The four gates match the record. Each of the four named
mutations turns its guard red. AC1-AC6 hold with `file:line` evidence. All round-2 items are
addressed, including the untagged-pane fallback, the destroy reason and the record time. The
UAT remains `NOT RUN` and the real-tmux user-option probe stays unmeasured; the code refuses a
launch with `CF999` and closes the new pane when tmux rejects the option, so that gap fails
loudly. F1 is a narrow follow-up, not a merge blocker.

## Gates

Run from the repo root on `94d15da7`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6590 passed in 376.74s (0:06:16)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match the spec's Fix round 2 line (`spec...md:158`) 6590 and the build record.

## Mutations (own export)

Export: detached worktree at `94d15da7`, removed after the checks. Baseline of the target
suites: `231 passed in 5.03s`.

| # | Mutation | Result | Red guard |
| --- | --- | --- | --- |
| 1 | refusal path leaves the untaggable pane open (no `kill-pane`) | **1 failed, 53 passed** | `test_should_raise_cf999_when_tmux_refuses_the_session_option` (`test_tmux_cli_api.py:344` asserts the kill) |
| 2 | relaunch matches panes by the option only (no registry-pid fallback) | **1 failed, 33 passed** | `test_should_replace_an_untagged_pane_when_the_registry_pid_matches_it` (`test_launch_session_handler.py:362`) |
| 3 | a relaunch does not kill the old pane set | **5 failed, 85 passed** | the three `test_should_keep_one_pane_per_agent_when_a_session_relaunches[...]` labels, the untagged-pane case, and `test_runner_app.py::test_should_keep_one_pane_when_a_crash_resumes_the_session` |
| 4 | the destroy branch follows the record's reason, not the step's | **1 failed, 33 passed** | `test_should_close_the_lab_panes_when_an_earlier_record_says_crash` (`test_advance_stop_usecase.py:303`) |

## Verified items

| Item | Read |
| --- | --- |
| Option before placeholder, kill on refusal | `new_window` writes `@celestia-session` with `_checked` before `_drop_placeholder` and `select-layout` (`tmux_cli_api.py:117-123`); on refusal it sends `kill-pane -t <pane>` and re-raises (`:118-121`). Mutation 1 red |
| Pid fallback, untagged panes | The list format carries a `-` sentinel and `#{pane_pid}` (`tmux_cli_api.py:24`); a relaunch matches an untagged pane by the registry pid (`launch_session_handler.py:200-220`); the end line accepts and then tags an untagged pane by its pid (`tmux_cli_api.py:184-201`); the destroy matches untagged panes by the Lab's registered pids (`advance_stop_usecase.py:162-210`). Mutations 2 and 3 red |
| Real crash-resume replacement | The tick respawns the dead pane, then the relaunch kills `%1` and tags only `%2` (`test_runner_app.py:846-905`) |
| Failed-list refusal | `_session_panes` lets a `panes_with_sessions` failure refuse the launch (`launch_session_handler.py:200-220`); the new pane is killed only after the old pane list is known, and the old pane only after the new pane lives (`:152-155`). Tests `test_launch_session_handler.py:377-410` |
| Guarded destroy | Each Lab log read is guarded (`advance_stop_usecase.py:185-194`), the registry read is guarded (`:197-203`), and the missing-entry destroy still closes the panes (`:71-80`). Tests `test_advance_stop_usecase.py:259-360` |
| Subagent count | A start clears only when a turn ends, so a mid-turn prompt or a system reminder keeps it (`running_subagents.py:17-56`); a start older than the 512 KB tail re-reads the file (`claude_transcript_api.py:29-45`). Tests `test_running_subagents.py:69-120`, `test_claude_transcript_api.py:122-139` |
| Model precedence | The input's model wins, the start record is the fallback (`write_meter_reading_usecase.py:71`), matching `status-line.md:11-13`; `test_should_print_the_input_model_when_the_record_names_another` (`test_write_meter_reading_usecase.py:119-127`) |
| Record-time precedence | Both writers use the record's own reason and time (`advance_stop_usecase.py:142-160`, `refresh_session_status_usecase.py:220-228`); `recorded_end_reason` maps an unknown value to `stop` (`session_end.py:27-30`). Tests `test_advance_stop_usecase.py:596-625`, `test_refresh_session_status_usecase.py:712-728` |
| UAT scenarios | Scenario 3 now waits on the Lab panes and needs only a non-empty before list (`TC-9.7-01...md:139-153`); Scenario 4 seeds an `operations-director` reading, asserts its baseline equals its cost, a sub-dollar day delta, and `by_role["operations-director"] == 0` (`:184-220`). No Given/When/Then line lacks the two trailing spaces |
| C27 date | The proposal records C27 as the leader's autonomous decision on 2026-12-05, outside the 2026-12-04 answers (`sprint-change-proposal...md:1430-1431`) |

## AC check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.7-1 | PASS | Placeholder marked and killed (`tmux_cli_api.py:152`, `launch_session_handler.py:156-157`, `:230-241`); every Agent pane tagged, a relaunch replaces it, and a refused launch keeps the old pane (`:152-155`, `:200-220`). Mutations 1-3 red |
| 9.7-2 | PASS | The line comes from the record's reason and time (`advance_stop_usecase.py:156-158`, `refresh_session_status_usecase.py:220-228`); the pane keeps `remain-on-exit`, the respawn matches option or pid (`tmux_cli_api.py:184-210`) |
| 9.7-3 | PASS | The step's reason selects the destroy (`advance_stop_usecase.py:150`); every Lab pane by option, or untagged by pid, is killed (`:162-180`), plus the entry's own pane (`:153`); mutation 4 red |
| 9.7-4 | PASS | First-seen reading before today starts at itself, today at `0.0` (`sum_meters_usecase.py:180-182`); Role from the newest start (`:204-215`). Test `test_sum_meters_usecase.py:150-180` |
| 9.7-5 | PASS | Today's first-seen reading counts in full (`:181`); `test_sum_meters_usecase.py:93-107` |
| 9.7-6 | PASS | Six-field plus cost line (`status_line_presenter.py:14-40`); input model first, record fallback, `effort.level` first, transcript start/result count (`write_meter_reading_usecase.py:61-95`, `running_subagents.py:9-56`) |

## Round-2 findings

| Round-2 item | State | Evidence |
| --- | --- | --- |
| F1 three relaunch labels run one scenario | open (low) | `test_launch_session_handler.py:337-359`; the real crash path is covered by `test_runner_app.py:846-905` |
| F2 fresh-session crash keeps the old pane | open (low) | `_session_panes` matches by session id or recorded pid; a new session id does not match. The contract is one pane per *session* |
| F3 UAT Scenario 3 exact pane count | closed | The Then now uses `test -s` on the before list (`TC-9.7-01...md:151-153`) |
| F4 UAT Scenario 4 total-spend equality | closed | It now checks the meter baseline and a sub-dollar delta (`:196-210`) |
| F5 real tmux / UAT unmeasured | open (accepted) | Spec "Not proven"; TC-9.7-01 stays `NOT RUN (drivable, unscheduled)` |

## New findings

**F1 — low, narrow race.** The destroy closes the entry's own pane with `kill_window(entry.window_id)`
after the option/pid sweep (`advance_stop_usecase.py:153`). That id bypasses the stale-pane guard
`print_pane_end` applies; after a tmux restart a reused `%n` could name another session's pane. The
sweep already covers a tagged pane, and the extra kill exists for a kept pane from the previous
runtime whose pid changed. Bound it to a pane that the Lab's window lists, or drop it when the
sweep found the same id.

**F2 — low, test quality.** `test_should_keep_one_pane_when_a_crash_resumes_the_session` asserts
`respond.panes == 2` (`test_runner_app.py:904`), which is the fake's pane-creation counter, not the
live pane count; the meaningful assertion is `session_of == {"%2": DEAD_SESSION}`.

**F3 — info.** The `_lab_session_ids` unreadable-log guard (`advance_stop_usecase.py:185-194`) has no
direct test; `FakeRecords` does not raise on read.

**F4 — info.** A start older than the 512 KB tail makes the status line re-read the whole transcript
when the tail count is zero (`claude_transcript_api.py:42-45`); acceptable at a 30 s refresh.

---

# Round 4 confirmation — head `a0b587bd`

Branch `feat/9-7-labs-tab-budget-truth`, head `a0b587bd`, base `main` at `8cfd5fe4`. Round-3
fix: `a0b587bd`. Verifier `verifier-9-7`.

**Verdict: PASS. Safe to merge**, with two documentation corrections (F1, F2). The four gates match
the record. Each of the three named mutations turns its guard red. AC1-AC6 hold. The code no
longer kills a bare recorded pane id, the old pane survives a failed commit, and the killed-resume
count reads zero.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6593 passed in 382.29s (0:06:22)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match the spec's Fix round 3 line (`spec...md:172`) 6593.

## Mutations (own export)

Export: detached worktree at `a0b587bd`, removed after the checks. Baseline: `80 passed in 1.29s`.

| # | Mutation | Result | Red guard |
| --- | --- | --- | --- |
| 1 | the destroy kills the recorded `entry.window_id` again | **2 failed, 33 passed** | `test_should_not_close_a_recycled_pane_id_owned_by_another_agent`; the destroy test |
| 2 | the old pane is killed before the registry and record commit | **1 failed, 34 passed** | `test_should_keep_the_old_pane_when_the_new_session_cannot_be_registered` |
| 3 | a turn end no longer clears the open starts (killed resume counted) | **2 failed, 13 passed** | `test_should_not_count_a_killed_resume_subagent_after_its_turn_ends`; `test_should_not_count_a_start_when_the_turn_ended_without_a_tool_call` |

## Verified items

| Item | Read |
| --- | --- |
| Owner-checked sweep only | The destroy calls `_close_lab_panes` and returns; the bare `kill_window(entry.window_id)` is gone (`advance_stop_usecase.py:149-153`). The sweep closes a pane by option or by a registered Lab pid only (`:172-180`). Mutation 1 red |
| Old pane kept on a failed launch | `old_panes` is read before the launch; the kill runs only after the registry save and the start record succeed (`launch_session_handler.py:152-158`, `:176`). A failed commit kills the new pane and keeps the old one (`:170-173`). Mutation 2 red |
| Killed-resume count | A turn that ends without a tool call clears every open start, so `[tool_use, prompt, end_turn]` reads 0 (`running_subagents.py:28-36`); the new test at `test_running_subagents.py:84-100`. Mutation 3 red |
| Tmux rows | The Find row matches the `#{pane_id} #{?@celestia-session,…,−} #{pane_pid}` format and the option-or-pid rule (`tmux.md:10`); the Close row says a bare recorded id is never killed (`:18`). The Open row's order differs from the code: see F1 |
| C27 record | Status and §5 name C1-C26 as the User's 2026-12-04 answers and C27 as the leader's 2026-12-05 decision (proposal `:5-8`, `:1554-1556`); §3 counts 28 clauses and adds C28 as also the leader's on 2026-12-05 (`:130-131`). Status and §5 omit C28 (F2). C27's amendment note repeats the Open-row order claim (F1) |

## ACs

AC1-AC6 remain PASS on the same evidence as the previous round; the changed files are the destroy
sweep (`advance_stop_usecase.py:149-180`), the launch ordering (`launch_session_handler.py:152-176`),
the subagent docstring/test, and the design rows. No AC-bearing behavior was removed: the relaunch
still replaces the pane, the end line still carries the record's reason and time, and the meter and
status line are untouched.

## New finding

**F1 — low, documentation.** The `tmux.md` Open row says the option is written first, then
`automatic-rename`, `remain-on-exit`, `select-layout`, "and only then the placeholder drop"
(`tmux.md:8`), and the C27 amendment calls this "the implemented write order". The code writes
`automatic-rename` and `remain-on-exit` before the option, drops the placeholder before
`select-layout` (`tmux_cli_api.py:108-123`). The material claims hold: the option is checked before
the placeholder drop, and a refusal kills the new pane. Correct the row's order, or reorder the two
window options and the layout in the code.

**F2 — low, record.** The proposal's Status (`:5-8`) and §5 handoff (`:1554-1556`) name only
C27 as the leader's 2026-12-05 decision, while §3 counts 28 clauses and includes C28 as also
settled by the leader (`:130-131`). Add C28 to the Status and §5 sentences.

**Open from earlier.** Round-3 F2 (`respond.panes` is a creation counter) and F3 (no direct test of
the unreadable-log guard) remain; both low. The UAT stays `NOT RUN (drivable, unscheduled)` and the
real-tmux user-option probe stays unmeasured.
