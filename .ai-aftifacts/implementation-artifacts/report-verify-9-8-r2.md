# Verify report — Story 9.8, round 2

Independent verifier, session `verifier-9-8`. Branch `feat/9-8-commands-end-sentence` at `4cf437ea`,
base `main` at `a2ddf5ea`. Branch commits: `aff1cd8f` (design correction), `c0f3e940` (build),
`4cf437ea` (round-1 fix). Code paths are clean against `HEAD` (`git diff HEAD -- runtime` empty).

**Verdict: PASS** — 4 of 4 acceptance criteria hold, the five round-1 behaviors go red under their own
mutations, and the design rows now match the code. One record defect: the build report is stale.

## Four gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted, exit 0 |
| 2 | `ruff check` | All checks passed, exit 0 |
| 3 | `pytest` | **6618 passed, 0 failed** in 380.85 s (0:06:20), exit 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail, exit 0 |

Counts match the spec and the report.

## Round-1 behaviors verified

- **Both signals.** `iterm_view.py:82` `if iterm.window_open() is True and tmux.view_attached():`. A User
  window with no Factory client opens (`test_should_open_a_window_when_iterm2_shows_a_user_window_and_no_factory_client`);
  a window plus a Factory client answers `ALREADY_ATTACHED`; a stale client with no window still opens.
  `tmux.view_attached()` (`tmux_cli_api.py:225-231`) counts control-mode clients of `factory` only.
- **Unknown probe opens.** `window_open` (`macos_iterm_api.py:62-73`) returns `True`/`False`/`None`;
  refusal, timeout and unwritable script are `None` (`:66-69`); `None` falls through `is True` and opens.
  The probe has its own bound `ITERM_PROBE_TIMEOUT = 2 s` (`timings.py:143`, used at
  `macos_iterm_api.py:67`), and the open script keeps `OSASCRIPT_TIMEOUT = 60 s` (`:59`).
- **`start` keeps `Started.`, `open` exits 1.** `_with_view` (`cli_app.py:345-354`) returns
  `Response.ok(response.message, response.data | {"summary": ...})`, so a refused view keeps the start
  result and exit 0; `open` alone returns `Response.failure(VIEW_FAILED, ...)` (`:550-556`) → exit 1.
  Tests: `test_should_keep_the_started_sentence_and_exit_zero_when_the_started_view_is_refused`,
  `test_should_print_one_sentence_and_exit_one_when_the_open_is_refused`.
- **`_loaded` 113 rule.** `LAUNCHCTL_NOT_FOUND = 113` (`macos_launchd_api.py:22`); `_loaded`
  (`:73-86`) returns `True` on exit 0, `returncode != 113` on any other nonzero, and `True` when
  `launchctl` cannot run. Param test `test_should_read_loaded_from_launchctl_print_when_status_asks`
  pins 0/113/1; `test_should_keep_cf601_when_launchd_cannot_answer` pins the `status` path.
- **Script folder.** Default is `Path.home() / ".celestia"` (`macos_iterm_api.py:47-48`), not `/tmp`;
  `test_should_write_the_script_under_the_factory_data_when_no_folder_is_passed` pins the parent, and
  `test_should_raise_cf613_when_the_script_cannot_be_written` pins an unwritable folder.
- **UAT order/precondition.** `TC-9.8-01` scenario 3 restarts the Factory after scenario 1's stop and
  waits for `has-session` (`:122-125`); scenario 4 restarts again (`:165-168`); the preconditions now set
  the iTerm2 tmux pair (`OpenTmuxWindowsIn 2`, `AutoHideTmuxClientSession true`) for the exact
  `OPENED` sentence.
- **Design rows.** `configuration.md` adds the 2 s probe row; `shared-domain.md:141` gives the
  `bool | None` tri-state, the `CF613` raise and `is_loaded` with the 113 rule; `user-control.md:9,23,26`
  and `macos-host.md:25-31` give `open` exit 1 / `start` exit 0, the both-signal rule, the 2 s boundary
  and the three fixed causes. All match the code.

## Mutations in the verifier's own export

Export: `git archive 4cf437ea` into a scratch folder. Baseline of the five touched test files:
**200 passed**. Each mutation ran alone; the restored tree passed 200 again.

| Mutation | Red tests (count) |
| --- | --- |
| Any-window back: `iterm_view.py:82` → `if iterm.window_open() is True:` | 1 failed: `test_should_open_a_window_when_iterm2_shows_a_user_window_and_no_factory_client` (returned `ALREADY_ATTACHED`) |
| Probe failure as no-window: `macos_iterm_api.py:68-69` → `return False` | 2 failed: `test_should_answer_unknown_when_the_window_probe_fails`, `..._times_out` |
| `start` drops the result: `cli_app.py:351-354` → `Response.ok(view.sentence, {"summary": view.sentence})` | 3 failed: `test_should_open_the_iterm2_view_after_an_ok_start_when_the_switch_is_on`, `test_should_keep_the_start_at_exit_zero_when_the_view_cannot_open`, `test_should_keep_the_started_sentence_and_exit_zero_when_the_started_view_is_refused` |
| `_loaded` fallback `True`: `macos_launchd_api.py:85-86` → `return True` | 2 failed: `test_should_read_loaded_from_launchctl_print_when_status_asks[not-found]`, `test_should_drop_a_stale_previous_plist_when_the_label_is_not_loaded` |
| `/tmp` folder: `macos_iterm_api.py:48` → `Path("/tmp")` | 1 failed: `test_should_write_the_script_under_the_factory_data_when_no_folder_is_passed` |

## AC check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.8-1 stop cadence, sentence, exit 0 | PASS | Unchanged from round 1: `STOP_PROGRESS_SECONDS = 5.0` (`timings.py:89`), `runner_commands.py:323` budgets poll + 2 s answer, `status_summary.py:28`, cadence tests green |
| 9.8-2 stopped status, exit 0 | PASS | `runner_commands.py:274-290`; only a 113 answer is "not loaded" (`macos_launchd_api.py:86`), an unknown launchd keeps `CF601` |
| 9.8-3 window decides with both signals | PASS | `iterm_view.py:82`; probe uses `System Events`, never `tell application "iTerm2"` (`macos_iterm_api.py:21-29`); `None` opens |
| 9.8-4 CF code, one sentence, no AppleScript | PASS | `macos_iterm_api.py:100-101` fixed `REFUSED`; `iterm_view.py:88-94` failed answer; `open` exit 1 (`cli_app.py:552-553`), `start` keeps `Started.` exit 0 (`:351-354`); no stderr or script text in the message |

CF613 stays in the `failed` row (`error-codes.md:61`), so exit 1 (`error_codes.py:11-16`) is correct.

## Findings

1. **Build report stale (blocking for the record, not the code).** `report-build-9-8.md` per-file rows
   still describe round 0: "`window_open() -> bool`" (now `bool | None`), "`open_view` judges
   `iterm.window_open()` instead of `tmux.view_attached()`" (now both), "`start` … does the same"
   (now keeps `Started.` and exits 0), and the gates row still says **6606 passed / 6 min 17 s** (now
   6618 / 6 min 20 s). The build commit names `c0f3e940`, not `4cf437ea`. Artifacts must hold the
   latest state; refresh this file before merge.
2. **UAT scenario 3 does not prove the stale client.** The client list is taken **before** iTerm2 quits
   (`TC-9.8-01...md:123-127`) and `stale-client-present` is written from that pre-quit file, so the case
   passes even if quitting iTerm2 killed the client. Re-list after the quit and require a non-empty
   `list-clients`, otherwise AC3's "even if a stale tmux client exists" is not exercised.
3. **Design edits lack an updated proposal.** `4cf437ea` changes `shared-domain.md`, `user-control.md`,
   `macos-host.md` and `configuration.md` (113 rule, both signals, 2 s probe, start/open exit split).
   `sprint-change-proposal-2026-12-04-epic-9-contracts.md` C28 covers only the round-0 design rows
   (`-e`, missing probe). Confirm the User approved these additional design corrections.
4. **Spec loop counter.** `spec-9-8...md:6` still says `review_loop_iteration: 0` while the file carries
   `## Fix round 1`. Cosmetic.
5. **UAT pair precondition timing.** The scenario sets the iTerm2 tmux pair with `defaults write` while
   iTerm2 may be running; iTerm2 can rewrite the domain on quit, and the case does not reopen iTerm2
   after the write. Read the pair back after the app restarts, not only from `defaults export`.

No code defect found. Safe to merge after finding 1 is fixed.
