# Verify report — Story 9.7, round 2

Story: 9.7 The Labs tab and the budget tell the truth (`epics.md:2374-2401`; CAP-7
`SPEC.md:102-118`; D7, D8, D9, D19; FR-45, NFR-3; AD-13; RD-3, RD-5; G1-G5). Branch
`feat/9-7-labs-tab-budget-truth`, head `88fb021a`, base `main` at `8cfd5fe4`. Round-1 fix:
`88fb021a` (with the design change `957bad1e`). Verifier `verifier-9-7`, independent of the
builder.

**Verdict: PASS. Safe to merge.** The four gates match the record. Each of the five named
mutations turns its guard red. AC1-AC6 hold with `file:line` evidence. Round-1 findings F1-F4
are closed. The UAT case remains `NOT RUN`, and the real-tmux user-option behavior stays
unmeasured; the new code refuses a launch with `CF999` when tmux rejects the option, so that
gap fails loudly, not silently.

## Gates

Run from the repo root on `88fb021a`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6581 passed in 387.76s (0:06:27)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match the spec's Fix round 1 line (`spec...md:139`) 6581 and the build record.

## Mutations (own export)

Export: detached worktree at `88fb021a`, removed after the checks. Baseline of the target
suites: `247 passed in 22.67s`.

| # | Mutation | Result | Red guard |
| --- | --- | --- | --- |
| 1 | `new_window` no longer sets `@celestia-session` | **6 failed, 77 passed** | `test_should_raise_cf999_when_tmux_refuses_the_session_option`; the three relaunch labels; the factory-tab argv test |
| 2 | no `_kill_session_panes(session_id)` before the launch | **4 failed, 83 passed** | `test_should_keep_one_pane_per_agent_when_a_session_relaunches[...]` (3); the runner-app factory-tab test |
| 3 | destroy closes the Validator pane only | **1 failed, 32 passed** | `test_should_close_the_panes_when_the_lab_is_destroyed` (`%8` Dev pane expected) |
| 4 | the story-end line is dropped in `refresh._print_end` | **1 failed, 33 passed** | `test_should_print_the_story_end_line_when_an_agents_own_process_recorded_the_end` |
| 5 | a first-seen reading starts at itself for every day (spend 0) | **12 failed, 17 passed** | `test_should_count_the_whole_cost...unregistered`; the 90 %/100 % day guards (`test_should_stop_the_claims_when_the_day_reaches_ninety_percent`, `test_should_notice_every_agent_once_when_the_day_reaches_one_hundred_percent`), `test_should_name_the_budget...`, `test_should_give_the_dm_one_notice...` |

## Verified items

| Item | Read |
| --- | --- |
| `@celestia-session`, checked | `new_window` tags the pane with `_checked("set-option", "-p", …)` (`tmux_cli_api.py:117`), so a refusing tmux raises `CF999`; mutation 1 red, test at `test_tmux_cli_api.py:275-295`. `panes_with_sessions` reads `list-panes -F '#{pane_id} #{@celestia-session}'` (`:163-176`) |
| Relaunch / crash / runtime restart | The handler lists panes by option and kills the pane of its own session before the launch (`launch_session_handler.py:152`, `:198-214`); the runner-app crash test asserts the respawn then `kill-pane %1` and the new pane `%2` (`test_runner_app.py:846-891`). Mutation 2 red |
| `lab-destroy` closes every Lab pane | `_close_lab_panes` takes every `session.started` id of the Lab's two Agents from their logs, then kills each tagged pane (`advance_stop_usecase.py:156-181`); the entry-gone race also closes them (`:71-80`). Test `test_advance_stop_usecase.py:259-292` asserts `%8` (ended Dev) and `%9` killed, `%10` (other) kept. Mutation 3 red |
| `story-end` line | `_print_end` uses the record's own reason and time (`refresh_session_status_usecase.py:216-224`), and the not-fresh branch still prints (`:138-142`); the test drives a real `final-save` then a tick (`test_refresh_session_status_usecase.py:712-727`). Mutation 4 red |
| Meter | A first-seen reading before today starts at itself, a today reading at `0.0` (`sum_meters_usecase.py:180-182`); the Role falls back to the newest start (`:204-215`); the new test covers an unregistered today session (`test_sum_meters_usecase.py:183-207`). Mutation 5 red |
| Guards | The day total feeds the 90 %/100 % budget guards and the DM notice; mutation 5 turns four guard tests red |
| Stale pane id | `print_pane_end` writes only when the pane's option equals the session (`tmux_cli_api.py:178-191`); `test_tmux_cli_api.py:246-257` |
| UAT case | Scenario 3 now finds every Lab pane by option, expects both, and requires the after list empty (`TC-9.7-01...md:127-152`); Scenario 4 checks a delta and the ended session's cost (`:161-206`). No Given/When/Then line lacks the two trailing spaces |

## AC check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.7-1 | PASS | Placeholder by `@celestia-placeholder` (`tmux_cli_api.py:140`), killed before the first Lab pane (`launch_session_handler.py:153`, `:213-225`); every Agent pane tagged (`:117`) and a relaunch replaces it (`:152`, `:198-214`). Mutation 1 and 2 red |
| 9.7-2 | PASS | `pane_end_line.py:6-9`; `remain-on-exit` (`tmux_cli_api.py:106`) and the guarded respawn (`:178-191`); the stop keeps every reason but destroy (`advance_stop_usecase.py:138-154`) and the tick prints the record's reason (`refresh_session_status_usecase.py:216-224`) |
| 9.7-3 | PASS | Destroy closes every Lab pane by option, ended ones included (`advance_stop_usecase.py:147-181`); test `:259-292`; mutation 3 red |
| 9.7-4 | PASS | `sum_meters_usecase.py:180-182`, `:204-215`; test `test_sum_meters_usecase.py:150-180` and the new `:183-207` |
| 9.7-5 | PASS | Today's first-seen reading starts at `0.0` (`:181`); test `test_sum_meters_usecase.py:93-107`; mutation 5 red |
| 9.7-6 | PASS | `status_line_presenter.py:14-40` renders the seven fields with `0 sub`; `write_meter_reading_usecase.py:61-95` takes Role/model from the registry and start record, effort from `effort.level`, the count from the transcript (`running_subagents.py`). The launch model wins (`test_write_meter_reading_usecase.py:119-129`); a start older than the 512 KB tail reads the whole file (`test_claude_transcript_api.py:122-139`) |

## Round-1 findings

| Round-1 item | State | Evidence |
| --- | --- | --- |
| F1 UAT Scenario 3 over-strict | closed | The case now compares only panes tagged with the Lab's session ids, and the code closes all of them (`advance_stop_usecase.py:147-181`) |
| F2 missing trailing spaces | closed | No Given/When/Then line fails the two-space check |
| F3 duplicated Role title map | closed | `github_writes.py:21` imports `ROLE_TITLES` from `role_title.py`; `test_role_title.py` pins one map |
| F4 unchecked session option | closed | `_checked` at `tmux_cli_api.py:117`; the CF999 test. The placeholder option remains unchecked, but the next Agent launch refuses `CF999` on a tmux without user options |
| F5 meter log rescan | open (info) | Unchanged; no AC depends on it |

## New findings

**F1 — low, test quality.** The three labels `relaunch`, `crash-resume`, `runtime-restart` run
the same two-launch scenario (`test_launch_session_handler.py:323-346`); only the label
changes. The real crash path is covered separately by `test_runner_app.py:846-891`. Keep the
labels or drop two of them.

**F2 — low.** A crash whose transcript is unreadable starts a new session id, and
`_kill_session_panes` matches by session id only, so the ended session's kept crash pane stays
beside the new one (two panes for one Agent). The contract the fix states is one pane per
*session* (RD-5 keeps the ended pane), so this is not an AC failure; record it in the case if
the intent is one pane per Agent.

**F3 — low, UAT brittleness.** Scenario 3 expects exactly two Lab panes
(`grep -c .` = `2`). A Lab that already worked two Stories keeps an older Dev pane, giving 3.
Run the case on a fresh Lab or assert the count the Given names.

**F4 — low, UAT brittleness.** Scenario 4 compares the whole day total before and after the old
reading. Another live Agent's cost rise between the two copies fails the equality although the
old reading correctly added $0. The seeded session is ended and stable, but shared Agents may
still spend; compare the seeded sessions' spend or hold the court idle.

**F5 — accepted gap.** The real tmux `set-option -p` on `factory-lab` and the live status-line
input are still unmeasured (spec "Not proven"), so TC-9.7-01 remains `NOT RUN (drivable,
unscheduled)`. The user option is now load-bearing: a tmux without it refuses the launch with
`CF999` instead of silently losing the pane.
