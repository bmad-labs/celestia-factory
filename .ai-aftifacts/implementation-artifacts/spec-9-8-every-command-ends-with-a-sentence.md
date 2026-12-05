---
id: '9.8'
title: 'Every command ends with a sentence'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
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
with exit 0, but the 5 s cadence itself was not pinned by its own test (D10). `status` read the runner
over the socket only: with the launchd job booted out, the CLI answered `CF601` instead of `stopped`
(D10). `open` judged `tmux.view_attached()`, a control-client count, so a stale client answered "already
open" while iTerm2 was closed (D12). A failed view returned the last stderr line, raw AppleScript text
included, and the script was built with `osascript -e`, which printed
`(29:42: syntax error: A class name can't go after this identifier. (-2740))` on 2026-12-03 (D11).

`status` now asks launchd when the socket refuses: no loaded job answers the stopped presenter with exit
0, while a loaded job that does not answer keeps `CF601`. `open` asks `ItermApi.window_open()`, which
probes the running process through `System Events`, so it never launches iTerm2. Every script is written
to a private file under `~/.celestia` and run as `osascript <file>`; a refusal becomes `CF613` with one
sentence naming the attach command, and no script text reaches the answer. A missing app still answers
the attach command with exit 0, as `macos-host.md`'s Failure row decides.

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
| 9.8-2 | `test_runner_commands.py` — `test_should_answer_stopped_with_exit_zero_when_the_runner_is_not_loaded`, `test_should_keep_cf601_when_the_runner_answers_nothing_and_the_job_is_loaded`, `test_should_keep_the_runners_answer_when_a_status_call_succeeds`; `apps/test_cli_app.py` — `test_should_answer_stopped_with_exit_zero_when_no_runner_and_no_loaded_job` |
| 9.8-3 | `shared/transports/cli/test_iterm_view.py` — `test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists`, `test_should_say_the_view_is_already_there_when_an_iterm2_window_is_open`; `shared/api/impl/test_macos_iterm_api.py` — `test_should_answer_true_when_the_iterm2_process_runs_a_window`, `test_should_answer_false_when_the_iterm2_process_runs_no_window` |
| 9.8-4 | `test_iterm_view.py` — `test_should_answer_cf613_with_one_sentence_when_the_view_cannot_open`; `test_macos_iterm_api.py` — `test_should_run_osascript_on_a_file_and_return_no_script_text`, `test_should_remove_the_script_file_when_osascript_refuses`, `test_should_raise_cf613_with_a_short_cause_when_osascript_fails`; `apps/test_cli_app.py` — `test_should_answer_cf613_with_one_sentence_and_exit_one_when_macos_refuses_the_automation`, `test_should_print_one_sentence_and_exit_one_when_the_open_is_refused`, `test_should_answer_cf613_and_exit_one_when_the_started_view_is_refused` |

## Implementation Notes

- **Window probe (G2).** `ItermApi.window_open()` is `System Events`' `exists process "iTerm2"` and, only
  when it runs, `count of windows > 0`. A `tell application "iTerm2"` probe would launch the app as a
  side effect of `open`. A probe that fails, times out or finds no app answers `False`.
- **Script file (D11, G4).** `MacosItermApi` writes the tell block with `mkstemp` under
  `~/.celestia` (mode 0600), runs `["osascript", <path>]`, and unlinks the file in `finally`, so a
  timeout leaves no file. The cause is one of three fixed short strings, never stderr.
- **Failure shape (G3).** `open_window` keeps `str | None`: a missing app returns the reason so the
  design keeps the attach command and exit 0. A script iTerm2 refused, a timeout and a missing
  `osascript` raise `FactoryError(CF613)`; `open_view` turns that into
  `ViewAnswer(sentence, failed=True)` and the CLI renders `CF613`.
- **Exit code.** `error-codes.md:61` puts `CF613` in the `failed` row, so its exit code is 1, not the
  plan's 3. The design table wins; no test asks for 3.
- **Status label.** `LaunchdApi.is_loaded(label)` reads `launchctl print`; a `launchctl` that cannot run
  answers `True`, so an unreadable job keeps `CF601`. The label is built only after the runner refuses,
  so a live answer never needs the repo's origin and `celestia status` still works outside a checkout.
- **No design edit.** Clause 28 on `main` already names `window_open`, `CF613` and `osascript <file>`.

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
| 3 | `pytest` | **6606 passed, 0 failed** (6 min 17 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.8-1 | PASS — the cadence holds at 2–5 s with a cheap poll, a 2 s answer bound and a 3 s poll; the answer is `Stopped. No Agent runs.` with exit 0 |
| 9.8-2 | PASS — no runner and no loaded job answers `state: stopped`, `Stopped. No Agent runs.`, exit 0; a loaded job keeps `CF601`; a live answer never reads launchd |
| 9.8-3 | PASS — a stale tmux client with iTerm2 closed opens the window; an iTerm2 window answers `ALREADY_ATTACHED` |
| 9.8-4 | PASS — `CF613` with one sentence naming the attach command; the script runs from a deleted file; no stderr or script text reaches the message; a missing app still exits 0 |

**UAT:** `TC-9.8-01` is `NOT RUN` (drivable, unscheduled). It needs one live court for the stop cadence
and a GUI automation refusal for its last scenario; no VM and no `tests/uat/run/` folder was used.

**Not proven:** the live `System Events` automation grant on `factory-lab`, a real 5 s cadence on a court
stop, and a real TCC refusal.
