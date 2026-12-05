# Plan — Story 9.8: Every command ends with a sentence

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** `stop`, `status` and `open` end with what happened, so a finished command never looks broken
(CAP-8, `SPEC.md:120-125`; `epics.md:2403-2422`; D10, D11, D12; FR-43, NFR-7; AD-1, D26).

**Done.** Each of the four criteria has a test that fails before the change; the four gates pass; G2 and G4
are confirmed before their code.

## Current state

- `stop` already has the cadence and the sentence: `_report_progress` writes to stderr
  (`runner_commands.py:225-231`), `_wait_until_stopped` prints on `line_seconds`, and the terminal answer is
  `Stopped. No Agent runs.` (`status_summary.py:28`) with exit 0 — the tests at
  `test_runner_commands.py:741,776,805` already assert both. What is not proven is the 5 s cadence itself.
- `status` reads the runner over the socket (`cli_app.py:206-213`): with the job booted out, `call_runner`
  raises and the CLI answers `CF601`, not `stopped` (D10's second half).
- `open` judges `tmux.view_attached()` (`iterm_view.py:64`), a tmux control client count
  (`tmux_cli_api.py:137-147`), so a stale client answers "already open" while iTerm2 is closed (D12).
- A failed view returns a sentence, not a code: `open_window` returns the last stderr line
  (`macos_iterm_api.py:49-52`), and `open_view` wraps it as `Open the Factory view with: … (<reason>)`
  (`:66-70`). `CF613 VIEW_FAILED` already exists (`error-codes.md:61`, `error_codes.py:252-253`).
- The script is built with `osascript -e` (`macos_iterm_api.py:35-41`); the 2026-12-03 `start` printed
  `(29:42: syntax error: A class name can't go after this identifier. (-2740))` (D11).

## Gaps (flag, do not invent)

**G1 — none for AC1 and AC2.** `status_summary.py:28` already holds the sentence and exit 0, and CAP-8 makes
`stopped` a state. The offline `status` is a code path, not a contract change.

**G2 — "judge the iTerm2 window" has no API.** `ItermApi` (`shared/domain/apis/iterm_api.py`) offers
`open_window` and `tmux_settings`; nothing answers whether a window exists. Recommendation: one method,
`window_open() -> bool`, implemented with `System Events` `exists process "iTerm2"` plus
`count of windows > 0` only when it runs, so the probe never launches the app; one row in
`01-project-structure/shared-domain.md`. Tier detail.

**G3 — `open`'s answer has no code path.** `open_view` returns `str`; the CLI wraps it as a success. AC4 wants
`CF613` on failure, so `open_view` returns a small result (`sentence`, `failed: bool`) or raises a
`FactoryError(CF613)` the CLI already renders. Code only; `user-control.md`'s `open` row needs the code
listed, tier detail.

**G4 — the `-2740` fix has no design row.** D11's fix is "write the script to a file and run `osascript
<file>`; never `-e`", and no design file names that mechanism; AD-1 D26 says only "AppleScript". Tier
detail; add one sentence to `04-egress-api/tmux.md` or the D26 note. Confirm before code.

## Files

| File | Change |
| --- | --- |
| `shared/api/impl/macos_iterm_api.py` | Write the script to a temp file under the Factory home (never `/tmp`), run `osascript <file>`, delete it in `finally`; a failure returns a short cause (`"iTerm2 refused the command"`, a timeout, "not installed") and never the AppleScript text. |
| `shared/api/impl/macos_iterm_api.py` + `shared/domain/apis/iterm_api.py` | `window_open() -> bool` (G2). |
| `shared/transports/cli/iterm_view.py` | Decide on `iterm.window_open()` instead of `tmux.view_attached()`; on a failed open return the failure with its cause, no raw text. |
| `apps/cli_app.py` | `open` and `start` answer `Response.failure(VIEW_FAILED, sentence)` when the view failed, and exit 3. |
| `shared/transports/cli/runner_commands.py` | `status`: a `CF601`/socket failure answers the stopped presenter (`stopped`, `Stopped. No Agent runs.`, exit 0) when the job is not loaded (`launchd.print` fails); any other failure keeps its code. |
| Tests | `test_iterm_view.py`, `test_macos_iterm_api.py`, `test_runner_commands.py`, `test_cli_app.py`, `test_launchd`/fake. |

No new dependency.

## First failing test

`runtime/celestia/shared/transports/cli/test_iterm_view.py`:

`test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists`

Arrange: a `FakeTmux` whose `view_attached()` answers `True` (the stale client) and a `FakeIterm` whose
`window_open()` answers `False`. Act: `open_view(tmux, iterm, …)`. Assert: `open_window` was called
once and the sentence is `OPENED` — today's code returns `ALREADY_ATTACHED` at `iterm_view.py:64`.

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 `stop` prints a progress line at least every 5 s and ends `Stopped. No Agent runs.`, exit 0 | `test_should_print_a_progress_line_every_five_seconds_when_the_stop_waits` in `test_runner_commands.py` (fake clock, six polls, three lines); the terminal sentence is already pinned at `:741` |
| 2 a stopped Factory answers `stopped` with exit 0, not a refusal | `test_should_answer_stopped_with_exit_zero_when_the_runner_is_not_loaded` in `test_runner_commands.py` |
| 3 `open` opens a window despite a stale tmux client | the first test; a case where a real window exists answers `ALREADY_ATTACHED` |
| 4 a failed view carries `CF613`, one sentence, no raw AppleScript | `test_should_answer_cf613_with_one_sentence_when_the_view_cannot_open` in `test_iterm_view.py`; `test_should_run_osascript_on_a_file_and_return_no_script_text` in `test_macos_iterm_api.py` |

## Behaviour

- **stop.** One line at least every 5 s (`STOP_PROGRESS_SECONDS`), each naming who saves; the answer is the
  stopped presenter, exit 0. A runner that never answers reaches the 205 s limit with its own sentence and
  code, as today.
- **status.** A runner that answers is read as today. No runner plus no loaded job answers `stopped`,
  `Stopped. No Agent runs.`, exit 0. A loaded job that does not answer keeps `CF601`.
- **open.** Windows are judged by iTerm2, not by tmux clients. A failed open answers `CF613` with one
  sentence: what failed, and `celestia open` again, or the manual `tmux … attach` command.
- **Script.** The script is a file; its text never reaches a message, a log or the spool.

## Risks

- **`osascript` file vs `-e`.** A file changes the quoting (no shell escaping), so the AppleScript must be
  built as text, and the temp file must be removed even on timeout. Test the file's content and its deletion.
- **A closed iTerm2.** `tell application "iTerm2" to count windows` launches the app, which would open it as
  a side effect of `status`. `window_open` must probe with `System Events` and only count when the process
  runs.
- **The stop timing.** The 5 s cadence is proven with a fake clock and a fake poll; the real 192 s wait must
  not gain a line per poll. Keep `line_seconds` the only source of the cadence.
- **TCC and SSH.** From SSH, even a file script can answer `-1743`/`-1728`; the sentence must name the manual
  command and never fail the command that called it (`start` still starts).

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: on `factory-lab`, `celestia stop` prints progress and the terminal sentence, `celestia status` answers
`stopped` with exit 0, and `celestia open` with iTerm2 closed opens one window. BLOCKED until a court
exists; the product's report is never the observation.
