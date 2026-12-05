# Verify report — Story 9.8, final confirmation

Independent verifier, session `verifier-9-8`. Branch `feat/9-8-commands-end-sentence` at `1bd153be`,
base `main` at `a2ddf5ea`. Branch commits: `aff1cd8f`, `c0f3e940`, `4cf437ea`, `b275fcb8`, `1bd153be`.
Code paths are clean against `HEAD` (`git diff HEAD -- runtime` empty).

**Verdict: PASS** — 4 of 4 acceptance criteria hold, the four round-2 behaviors go red under their own
mutations, and the record now describes the final tree.

## Four gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted, exit 0 |
| 2 | `ruff check` | All checks passed, exit 0 |
| 3 | `pytest` | **6624 passed, 0 failed** in 377.34 s (0:06:17), exit 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail, exit 0 |

Counts match the spec and the build report.

## Round-2 behaviors verified

- **60 s first probe, 2 s later.** `MacosItermApi.__init__` sets `_probe_wait = OSASCRIPT_TIMEOUT` (60 s)
  at `macos_iterm_api.py:48-49`; `window_open` uses it (`:76`) and the `finally` resets it to
  `ITERM_PROBE_TIMEOUT` (2 s, `timings.py:143`) after the first attempt (`:78-79`). Test
  `test_should_answer_true_when_the_iterm2_process_runs_a_window` pins `timeout == 60` then `2`.
- **Three contained faults.** `iterm_view.py:80-92`: the window check (`window_open` + `view_attached`)
  catches `FactoryError` → `_failed_view(error.message)` and `OSError` → "the view check did not answer";
  `open_placeholder` catches the same (`:94-99`); `open_window` keeps the round-1 `CF613` guard (`:100-105`).
  Tests: `test_should_answer_cf613_when_the_window_check_raises`, `..._the_tmux_client_check_raises`,
  `..._the_placeholder_cannot_open`; CLI `test_should_keep_started_and_exit_zero_when_the_tmux_view_check_raises`.
- **`start` keeps `Started.`, exit 0, names `CF613`.** `_with_view` (`cli_app.py:345-358`) returns
  `Response.ok` always; a failed view prefixes `CF613: ` to the summary. CLI test expects
  `Started. CF613: Open the Factory view with: … (iTerm2 refused the command).` and exit 0.
  `open` still returns `Response.failure(VIEW_FAILED, …)` → exit 1 (`:554-558`).
- **Second-open wait.** `_wait_for_attached` (`iterm_view.py:172-193`) polls `view_attached` every 0.25 s
  up to `ITERM_VIEW_SESSION_WAIT` (10 s) after a successful open (`:107`); a tmux fault ends the wait
  silently. Tests: `test_should_wait_for_the_client_to_attach_before_it_answers_opened` (3 checks, 0.5 s)
  and `test_should_not_open_a_second_window_when_a_second_open_runs_after_the_client_attaches`.
- **Unwritable-folder cause.** `_write_script` raises
  `CF613: the view script could not be written in <folder>` for both the `mkdir`/`mkstemp` and the write
  fault (`macos_iterm_api.py:117-127`); the test asserts the exact message (`test_macos_iterm_api.py:181-194`).
- **UAT order and grants.** Scenario 3 lists clients **after** iTerm2 quits and marks the stale-client leg
  BLOCKED when the list is empty; scenario 3 restarts after scenario 1's stop and scenario 4 restarts again;
  the preconditions add the System Events grant step and write + quit + read back the tmux pair.
- **C29.** `sprint-change-proposal-2026-12-04-epic-9-contracts.md` C29 records the four rules (open exit 1 /
  start exit 0 with `CF613`; first-60/later-2 probe with `None`; script under `~/.celestia`, 0600, removed
  in `finally`; launchd 113), and the design rows in `configuration.md:114`, `shared-domain.md:141`,
  `user-control.md:9,23,26`, `macos-host.md:25,31-32` match the code.
- **Record.** `report-build-9-8.md` now names `c0f3e940` and `4cf437ea`, the per-file rows describe the
  both-signal view, `bool | None`, the first-60/later-2 probe and the start/open split, and its gate row is
  6624 passed / 6 min 37 s.

## Mutations in the verifier's own export

Export: `git archive 1bd153be` into a scratch folder. Baseline of the five touched test files:
**206 passed**. Each mutation ran alone; the restored tree passed 206 again.

| Mutation | Red tests (count) |
| --- | --- |
| 2 s first probe: `_probe_wait = ITERM_PROBE_TIMEOUT...` | 1 failed: `test_should_answer_true_when_the_iterm2_process_runs_a_window` (first timeout 2 ≠ 60) |
| Unguarded placeholder: drop the `try` around `tmux.open_placeholder` | 1 failed: `test_should_answer_cf613_when_the_placeholder_cannot_open` (raw `FactoryError` escaped) |
| `start` exit 1: `_with_view` returns `Response.failure` when `view.failed` | 2 failed: `test_should_keep_the_started_sentence_and_exit_zero_when_the_started_view_is_refused`, `test_should_keep_started_and_exit_zero_when_the_tmux_view_check_raises` |
| No attach wait: remove `_wait_for_attached(...)` | 2 failed: `test_should_wait_for_the_client_to_attach_before_it_answers_opened`, `test_should_not_open_a_second_window_when_a_second_open_runs_after_the_client_attaches` |

## AC check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.8-1 stop cadence, sentence, exit 0 | PASS | `STOP_PROGRESS_SECONDS = 5.0` (`timings.py:89`), `runner_commands.py:323`; cadence tests green in the full run |
| 9.8-2 stopped status, exit 0 | PASS | `runner_commands.py:274-290`; only `launchctl print` exit 113 is "not loaded" (`macos_launchd_api.py:22,73-86`) |
| 9.8-3 window plus client decides | PASS | `iterm_view.py:82-87`; probe uses `System Events` only (`macos_iterm_api.py:21-29`); `None` opens; post-open wait closes the second-open race |
| 9.8-4 CF code, one sentence, no AppleScript | PASS | `macos_iterm_api.py:117-127,100-102`; `iterm_view.py:100-118`; `open` exit 1 (`cli_app.py:554-558`), `start` keeps `Started.` + `CF613: ` exit 0 (`:345-358`); the three tmux/view faults answer the same sentence |

CF613 stays in the `failed` row (`error-codes.md:61`) → exit 1 (`error_codes.py:11-16`). Correct.

## Findings

1. **C29's dates contradict each other and the calendar.** The proposal says C28/C29 were "settled the same
   day" as the 2026-12-05 note (`:8`), then says C29 was settled "on 2026-12-07" (`:133, :1555-1558`).
   Today is 2026-12-05, so part of the clause is forward-dated. Fix the C29 date before the proposal is
   treated as the approved record.
2. **Build commit list omits the final head.** `report-build-9-8.md:4` names `c0f3e940` and `4cf437ea` but
   defers round 2 to "this file's commit" instead of naming `b275fcb8` / `1bd153be`. Cosmetic; the diff
   itself is described correctly.

No code defect found. The design rows, proposal, UAT case and build report agree with the code.
