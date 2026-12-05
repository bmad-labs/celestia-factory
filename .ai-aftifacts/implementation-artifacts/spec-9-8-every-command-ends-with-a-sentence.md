---
id: '9.8'
title: 'Every command ends with a sentence'
status: 'in-review'
epic: '9'
review_loop_iteration: 2
baseline_commit: 'a2ddf5ea'
---

# 9.8 Every command ends with a sentence

Source: `epics.md:2403-2422`. Requirements: FR-43, NFR-7. Capability: CAP-8
(`SPEC.md:120-125`). Decisions: D10, D11, D12; AD-1, D26.

As the User,
I want `stop`, `status` and `open` to end with what happened,
So that a finished command never looks broken (FR-43, NFR-7).

## Story

`stop` already printed the headline, a line on `STOP_PROGRESS_SECONDS` and `Stopped. No Agent runs.`
with exit 0, and the cadence was already pinned at 2–5 s; this Story keeps those tests green (D10).
`status` read the runner
over the socket only: with the launchd job booted out, the CLI answered `CF601` instead of `stopped`
(D10). `open` judged `tmux.view_attached()`, a control-client count, so a stale client answered "already
open" while iTerm2 was closed (D12). A failed view returned the last stderr line, raw AppleScript text
included, and the script was built with `osascript -e`, which printed
`(29:42: syntax error: A class name can't go after this identifier. (-2740))` on 2026-12-03 (D11).

`status` now asks launchd when the socket refuses: no loaded job answers the stopped presenter with exit
0, while a loaded job that does not answer keeps `CF601`; only `launchctl print` exit 113 is "not loaded".
`open` asks `ItermApi.window_open()` and `tmux.view_attached()` together: the window may be the User's
own shell, and a client may have outlived the app, so "already open" needs both. The probe asks the
running process through `System Events` with a 2 s bound and never launches iTerm2; an unanswered probe
is `None`, and the view opens rather than answer a wrong "already open". Every script is written to a
private file under `~/.celestia` and run as `osascript <file>`; a refusal becomes `CF613` with one
sentence naming the attach command, and no script text reaches the answer. `celestia open` alone exits 1
on that refusal; `celestia start` keeps its `Started.` result and data, adds the sentence, and exits 0. A
missing app still answers the attach command with exit 0, as `macos-host.md`'s Failure row decides.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | `celestia stop` with live Agents | one progress line at least every 5 s, then `Stopped. No Agent runs.` and exit 0 | `epics.md:2408-2410` |
| 2 | a stopped Factory and `celestia status` | `stopped` with exit 0, not a refusal | `epics.md:2412-2414` |
| 3 | `celestia open` and iTerm2 is closed | it opens the window even if a stale tmux client exists | `epics.md:2416-2418` |
| 4 | the view cannot open | the answer carries a `CF` code, one sentence, no raw AppleScript error | `epics.md:2420-2422` |

## AC to test

| AC | Test |
| --- | --- |
| 9.8-1 | `shared/transports/cli/test_runner_commands.py` — `test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits`, `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound`, `test_should_keep_the_cadence_when_one_poll_takes_three_seconds`; the terminal sentence and exit 0 are pinned by `test_should_say_no_agent_is_still_saving_then_the_stopped_summary_when_none_is_left` and the other stop tests |
| 9.8-2 | `test_runner_commands.py` — `test_should_answer_stopped_with_exit_zero_when_the_runner_is_not_loaded`, `test_should_keep_cf601_when_the_runner_answers_nothing_and_the_job_is_loaded`, `test_should_keep_cf601_when_launchd_cannot_answer`, `test_should_keep_the_runners_answer_when_a_status_call_succeeds`; `shared/api/impl/test_macos_launchd_api.py` — `test_should_read_loaded_from_launchctl_print_when_status_asks`, `test_should_read_a_loaded_job_as_loaded_when_launchctl_cannot_run`; `apps/test_cli_app.py` — `test_should_answer_stopped_with_exit_zero_when_no_runner_and_no_loaded_job` |
| 9.8-3 | `shared/transports/cli/test_iterm_view.py` — `test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists`, `test_should_open_a_window_when_iterm2_shows_a_user_window_and_no_factory_client`, `test_should_open_a_window_when_the_window_probe_cannot_answer`, `test_should_say_the_view_is_already_there_when_an_iterm2_window_and_a_factory_client_exist`; `shared/api/impl/test_macos_iterm_api.py` — `test_should_answer_true_when_the_iterm2_process_runs_a_window`, `test_should_answer_false_when_the_iterm2_process_runs_no_window`, `test_should_answer_unknown_when_the_window_probe_fails` |
| 9.8-4 | `test_iterm_view.py` — `test_should_answer_cf613_with_one_sentence_when_the_view_cannot_open`; `test_macos_iterm_api.py` — `test_should_run_osascript_on_a_file_and_return_no_script_text`, `test_should_remove_the_script_file_when_osascript_refuses`, `test_should_raise_cf613_with_a_short_cause_when_osascript_fails`, `test_should_raise_cf613_when_the_script_cannot_be_written`, `test_should_write_the_script_under_the_celestia_folder_when_no_folder_is_passed`; `apps/test_cli_app.py` — `test_should_answer_cf613_with_one_sentence_and_exit_one_when_macos_refuses_the_automation`, `test_should_print_one_sentence_and_exit_one_when_the_open_is_refused`, `test_should_keep_the_started_sentence_and_exit_zero_when_the_started_view_is_refused` |

## Implementation Notes

- **Window probe (G2).** `ItermApi.window_open()` is `System Events`' `exists process "iTerm2"` and, only
  when it runs, `count of windows > 0`, with a 2 s bound. A `tell application "iTerm2"` probe would launch
  the app as a side effect of `open`. No app answers `False`; a refusal or timeout answers `None`, and
  `open_view` opens on `None` rather than claim the view is already there.
- **Both signals (D12).** `open_view` answers `ALREADY_ATTACHED` only when `window_open() is True` and
  `tmux.view_attached()`. A User window with no client opens; a stale client with no window opens. The
  rarer pair, a stale client in a User window, reads as open: the two signals cannot separate it, and a
  second window on every run is worse. `test_should_treat_a_stale_client_with_a_user_window_as_open_when_both_signals_are_true`
  pins that accepted limit.
- **Script file (D11, G4).** `MacosItermApi` writes the tell block with `mkstemp` under
  `~/.celestia` (mode 0600), runs `["osascript", <path>]`, and unlinks the file in `finally`, so a
  timeout leaves no file. The cause is one of three fixed short strings, never stderr.
- **Failure shape (G3).** `open_window` keeps `str | None`: a missing app returns the reason so the
  design keeps the attach command and exit 0. A script iTerm2 refused, a timeout and a missing
  `osascript` raise `FactoryError(CF613)`; `open_view` turns that into
  `ViewAnswer(sentence, failed=True)` and `celestia open` renders `CF613`. `celestia start` keeps its
  own answer and adds the sentence with exit 0, because the Factory did start.
- **Exit code.** `error-codes.md:61` puts `CF613` in the `failed` row, so `open`'s exit code is 1, not
  the plan's 3. The design table wins; no test asks for 3.
- **Status label.** `LaunchdApi.is_loaded(label)` reads `launchctl print`; only exit 113 is "not loaded",
  so an unreadable launchd or a missing GUI domain keeps `CF601`. The label is built only after the
  runner refuses, so a live answer never needs the repo's origin.
- **Design rows.** `shared-domain.md:141` names `window_open` and the raise; `macos-host.md:25-31` names
  `osascript <file>`, the two signals, the 2 s probe and the fixed causes; `error-codes.md:61` names
  `CF613`; `user-control.md:9,23,26-27` names the exit codes. Round 1 corrected those rows in place.

## Verification

Branch `feat/9-8-commands-end-sentence`, from `main` at `a2ddf5ea`.

**Red before the fix.** The first failing test
`test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists` failed against the
pre-change `iterm_view.py`, which judged the stale tmux client:

```text
>       assert result.sentence == OPENED
E       AttributeError: 'str' object has no attribute 'sentence'
1 failed in 0.04s
```

The pre-change `open_view` returned `ALREADY_ATTACHED` on that arrange; the tmux fake answered
`view_attached() == True` while iTerm2 was closed.

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6624 passed, 0 failed** (6 min 37 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.8-1 | PASS — the cadence holds at 2–5 s with a cheap poll, a 2 s answer bound and a 3 s poll; the answer is `Stopped. No Agent runs.` with exit 0 |
| 9.8-2 | PASS — no runner and no loaded job answers `state: stopped`, `Stopped. No Agent runs.`, exit 0; a loaded job with a dead process and an unreadable launchd both keep `CF601`; only `launchctl print` exit 113 is "not loaded"; a live answer never reads launchd |
| 9.8-3 | PASS — a stale client with iTerm2 closed opens; a User window with no client opens; an unanswered probe opens; only a window plus a Factory client answers `ALREADY_ATTACHED` |
| 9.8-4 | PASS — `CF613` with one sentence naming the attach command from `open` (exit 1); the script runs from a deleted file under `~/.celestia`; no stderr or script text reaches the message; `start` keeps `Started.` with exit 0; a missing app still exits 0 |

**UAT:** `TC-9.8-01` is `NOT RUN` (drivable, unscheduled). Scenario 3 restarts the Factory after the stop
and the tmux pair is a precondition; it needs one live court and a GUI automation refusal; no VM and no
`tests/uat/run/` folder was used.

**Not proven:** the live `System Events` automation grant on `factory-lab`, a real 5 s cadence on a court
stop, and a real TCC refusal.

## Fix round 1

| Row | Fix | Test |
| --- | --- | --- |
| Any iTerm2 window counted as the Factory view (H1, E1) | `open_view` answers `ALREADY_ATTACHED` only when `iterm.window_open() is True` and `tmux.view_attached()`; the client is the missing second half | `test_iterm_view.py` — `test_should_open_a_window_when_iterm2_shows_a_user_window_and_no_factory_client`, `test_should_say_the_view_is_already_there_when_an_iterm2_window_and_a_factory_client_exist`; the stale-client case stays green |
| Probe failure read as "no window" (H2, E2) | `window_open() -> bool \| None`; a refusal or timeout is `None`, the probe has its own 2 s bound, and `open_view` opens on `None` | `test_macos_iterm_api.py` — `test_should_answer_unknown_when_the_window_probe_fails`, `test_should_answer_unknown_when_the_window_probe_times_out`, `test_should_answer_true_when_the_iterm2_process_runs_a_window` (timeout 2); `test_iterm_view.py` — `test_should_open_a_window_when_the_window_probe_cannot_answer` |
| A refused view after a good `start` lost the start result (H3, E4) | `_with_view` keeps the start's message and data, adds the one sentence, exits 0; `open` alone still exits 1 with `CF613` | `test_cli_app.py` — `test_should_keep_the_started_sentence_and_exit_zero_when_the_started_view_is_refused`, `test_should_print_one_sentence_and_exit_one_when_the_open_is_refused` |
| `_loaded` read any launchctl failure as "no job" (H9) | Only exit 113 is "not loaded"; a wrong nonzero, a missing GUI domain or an unreadable launchctl keeps `CF601` | `test_macos_launchd_api.py` — `test_should_read_loaded_from_launchctl_print_when_status_asks` (0/113/1), `test_should_read_a_loaded_job_as_loaded_when_launchctl_cannot_run`, `test_should_keep_the_previous_plist_when_launchctl_answers_an_unknown_failure`; `test_runner_commands.py` — `test_should_keep_cf601_when_launchd_cannot_answer` |
| Script folder unproven (gap 1) | The default folder is pinned to `~/.celestia`; an unwritable folder is `CF613` with a short cause | `test_macos_iterm_api.py` — `test_should_write_the_script_under_the_celestia_folder_when_no_folder_is_passed`, `test_should_raise_cf613_when_the_script_cannot_be_written` |
| Accepted limit | A stale client inside a User window still reads as open; the two signals cannot separate it and a second window on every run is worse | `test_iterm_view.py` — `test_should_treat_a_stale_client_with_a_user_window_as_open_when_both_signals_are_true` |
| UAT order (gap 3) | Scenario 3 restarts the Factory after scenario 1's stop; scenario 4 restarts again; the tmux pair is a precondition for the exact sentence; the two wrapped markers end in two spaces | `tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md` |
| Design and report text | `user-control.md` exit wording (`open` 1, `start` 0), `macos-host.md` fixed causes and 2 s probe, `shared-domain.md` tri-state and `is_loaded`, `configuration.md` 2 s row; build report names `c0f3e940` | the design rows and `report-build-9-8.md` |

**Gates on round 2:** `ruff format --check` 1151 files already formatted; `ruff check` All checks passed;
`pytest` **6624 passed, 0 failed** (6 min 37 s); `node --test` 37 pass, 0 fail.


## Fix round 2

| Row | Fix | Test |
| --- | --- | --- |
| First System Events grant (B1) | The first probe waits the `osascript` 60 s bound, because a User dialog is not a 2 s event; later probes use 2 s, so a granted probe answers `True` and `ALREADY_ATTACHED` is reachable | `test_macos_iterm_api.py` — `test_should_answer_true_when_the_iterm2_process_runs_a_window` (first call 60 s, second 2 s) |
| View faults escaped (N1) | `window_open()`, `view_attached()` and `open_placeholder()` are guarded: a `FactoryError`/`OSError` becomes the one `CF613` sentence, so `start` keeps `Started.` and exit 0 | `test_iterm_view.py` — `test_should_answer_cf613_when_the_window_check_raises`, `test_should_answer_cf613_when_the_tmux_client_check_raises`, `test_should_answer_cf613_when_the_placeholder_cannot_open`; `test_cli_app.py` — `test_should_keep_started_and_exit_zero_when_the_tmux_view_check_raises` |
| `start` names the code (B3) | A refused view after a good start keeps the result and adds `CF613: ` before the sentence, exit 0 | `test_cli_app.py` — `test_should_keep_the_started_sentence_and_exit_zero_when_the_started_view_is_refused` |
| Second-open race (B4) | After a successful open the CLI waits up to `ITERM_VIEW_SESSION_WAIT` for the client to attach, so a second open reads both signals and adds no window | `test_iterm_view.py` — `test_should_wait_for_the_client_to_attach_before_it_answers_opened`, `test_should_not_open_a_second_window_when_a_second_open_runs_after_the_client_attaches` |
| Unwritable folder cause (B5) | The `CF613` cause names the folder: `the view script could not be written in <folder>`, not `osascript did not run` | `test_macos_iterm_api.py` — `test_should_raise_cf613_when_the_script_cannot_be_written` |
| Script folder wording (B7) | The test and row say `~/.celestia`, the parent of every Factory home, not "the Factory data" | the renamed test and `macos-host.md` Command row |
| UAT order and grant (B6, findings 2/5) | Scenario 3 lists clients after the quit and marks the stale leg BLOCKED when empty; the pair is written, iTerm2 quits, then the values are read back; the System Events grant is a precondition step | `tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md` |
| Proposal and report | Clause 29 records the four view rules, the parent folder and the first-60/later-2 probe; the build report counts are 6618 and its per-file rows name `bool \| None` and the both-signal view | the proposal and `report-build-9-8.md` |

**Gates on round 2:** `ruff format --check` 1151 files already formatted; `ruff check` All checks passed;
`pytest` **6624 passed, 0 failed**; `node --test` 37 pass, 0 fail.
