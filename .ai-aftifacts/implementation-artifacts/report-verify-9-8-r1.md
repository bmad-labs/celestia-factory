# Verify report — Story 9.8, round 1

Independent verifier, session `verifier-9-8`. Branch `feat/9-8-commands-end-sentence` at `c0f3e940`,
base `main` at `a2ddf5ea`. Working tree on the code paths is clean (`git diff HEAD -- runtime` empty).

**Verdict: PASS** — 4 of 4 acceptance criteria hold, and each one goes red under its own mutation.

## Four gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted, exit 0 |
| 2 | `ruff check` | All checks passed, exit 0 |
| 3 | `pytest` | **6606 passed, 0 failed** in 387.96 s (0:06:27), exit 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail, exit 0 |

The counts match `report-build-9-8.md` and the spec's `## Verification` table.

## Mutations in the verifier's own export

Export: `git archive c0f3e940` into a scratch folder (no `.git`, no builder state). Baseline of the four
touched test files in that export: **168 passed**. Each mutation ran alone and the tree was restored
before the next; the restored export passed 168 again.

| AC | Mutation | Red test (count) |
| --- | --- | --- |
| 9.8-1 | `runner_commands.py:323` — replace `report(_progress_line(...))` with `pass`, so the wait prints only the headline | 3 failed: `test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits` (`assert 0 >= 3` on gaps), `..._whole_answer_bound`, `..._three_seconds` |
| 9.8-2 | `runner_commands.py:274` — return the runner's `CF601` refusal without the launchd check | 2 failed: `test_should_answer_stopped_with_exit_zero_when_the_runner_is_not_loaded` (exit 1 ≠ 0), `test_cli_app.py::test_should_answer_stopped_with_exit_zero_when_no_runner_and_no_loaded_job` (exit 1 ≠ 0) |
| 9.8-3 | `iterm_view.py:78` — `if tmux.view_attached():` instead of `iterm.window_open()` | 2 failed: `test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists` (`ALREADY_ATTACHED` returned for a stale client), `test_should_say_the_view_is_already_there_when_an_iterm2_window_is_open` |
| 9.8-4 | `macos_iterm_api.py:98` — `FactoryError(VIEW_FAILED, completed.stderr.strip() or REFUSED)` | 3 failed: `test_should_raise_cf613_with_a_short_cause_when_osascript_fails[refused]` (`"refused"` ≠ `"iTerm2 refused the command"`), `test_cli_app.py::test_should_answer_cf613_with_one_sentence_and_exit_one_when_macos_refuses_the_automation`, `..._when_the_started_view_is_refused` |

AC1 mutation gap explosion, AC2 wrong exit code, AC3 wrong sentence, AC4 stderr leak into the message.
The tests are not tautological against the changed lines.

## AC check (own reading, `file:line`)

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.8-1 stop cadence + sentence + exit 0 | PASS | `timings.py:89` `STOP_PROGRESS_SECONDS = 5.0`; `runner_commands.py:323` `due = printed_at + watch.line_seconds - (watch.poll + STOP_POLL_ANSWER_TIMEOUT...)`; `runner_commands.py:308-310` terminal answer from the runner; `status_summary.py:28` `"stopped": "Stopped. No Agent runs."`; test asserts 2 s ≤ gap ≤ 5 s and the summary/exit 0 (other stop tests) |
| 9.8-2 stopped status, exit 0 | PASS | `runner_commands.py:274-291`: live runner answer wins; `CF601` + `launchd.is_loaded(label())` False → `Response.ok(... {"state": "stopped", "summary": HEADLINES["stopped"]})`; loaded job keeps `CF601` (`runner_commands.py:286-288`); `MacosLaunchdApi.is_loaded` (`macos_launchd_api.py:78-79`) reuses `launchctl print` and answers `True` when launchctl cannot run |
| 9.8-3 window decides, not the client count | PASS | `iterm_view.py:78` `if iterm.window_open():`; `macos_iterm_api.py:22-29` probe is `System Events` `exists process "iTerm2"` + `count of windows`, never `tell application "iTerm2"`; test asserts `window_checks == 1` and `commands == [ATTACH]` with `FakeTmux.view_attached() is True` |
| 9.8-4 CF code, one sentence, no AppleScript | PASS | `macos_iterm_api.py:97-98` non-zero exit → `FactoryError(VIEW_FAILED, REFUSED)`; timeout `:88-92`; missing tool `:93-94`; `iterm_view.py:82-90` wraps it as a failed `ViewAnswer`; `cli_app.py:548-551` / `:345-347` render `Response.failure(VIEW_FAILED, sentence)`; the sentence is `Open the Factory view with: tmux -L celestia -CC attach -d -t factory (iTerm2 refused the command).` |

## Spot checks

- **`window_open` does not launch iTerm2.** `WINDOW_PROBE_SCRIPT` (`macos_iterm_api.py:21-29`) uses
  `System Events` and only counts windows when the process exists; the test pins
  `'tell application "iTerm2"' not in scripts[0]`.
- **`osascript <file>` path.** `_run_script` (`:72-99`) writes via `mkstemp` (0600) under `~/.celestia`,
  runs `["osascript", str(path)]` (`:80-87`), and unlinks in `finally` (`:95-96`). Tests read the file
  content, assert `argv[1] != "-e"`, deletion on refusal, and `timeout == 60` (matches
  `configuration.md:113`). No `-e` remains in the view path.
- **Stop cadence constant.** `STOP_PROGRESS_SECONDS = 5.0`; line budget subtracts the poll plus the
  worst-case 2 s answer bound, so a cheap poll prints about every 2 s and a 3 s poll stays ≤ 5 s.
- **Record counts.** The progress line's count comes from `saving()` (shutdown record):
  `_saving_phrase` (`:335-345`), and `test_should_count_one_agent_fewer_when_a_final_save_arrives` pins
  5 → 4. The tests use the record's count, not a stub sentence.
- **CF613 exit code.** `error-codes.md:61` puts `CF613 VIEW_FAILED` in the `failed` row;
  `EXIT_CODES[Status.FAILED] = 1` (`error_codes.py:11-16`) and `VIEW_FAILED` is `Status.FAILED`
  (`:252-253`). Exit 1 is correct; the plan's 3 was wrong and the build report records the deviation.
- **UAT.** `tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md` exists, `NOT RUN`, with
  the four scenarios, `$PROJECT_ROOT`/`$RUN_DIR`, evidence paths, and a row in `tests/uat/test-plan.md`.
- **Design coverage on `main`.** `shared-domain.md:141` names `window_open`; `macos-host.md:25` and
  `user-control.md:26` name `osascript <file>`; `error-codes.md:61` names `CF613`. No design file was
  edited by this branch.

## Findings (non-blocking)

1. **Design text stale on the failure cause.** `04-egress-api/macos-host.md:31` still says
   "reason = last stderr line", while `macos_iterm_api.py:98` sends the fixed `"iTerm2 refused the
   command"`. AC4 and the same row's "no raw AppleScript text" favour the code; the row needs a one-line
   correction (`bmad-correct-course`, not a code change).
2. **Weak UAT scenario 3 assertion.** It expects the exact `Opened the Factory view in iTerm2 (Factory
   and Labs tabs).` sentence, which `iterm_view.py:93-97` only prints when `tmux_tabs_state` is `READY`.
   The case sets no precondition for the iTerm2 tmux pair, so it fails on a default VM even when the
   window opens. Add the pair as a precondition or assert `startswith("Opened the Factory view")`.
3. **Spec citation.** `spec-9-8...md:71` calls the design carrier "Clause 28"; the actual lines are
   `shared-domain.md:141`, `macos-host.md:25`, `error-codes.md:61`. Substance holds; the label is wrong.
4. **Build SHA not recorded.** `report-build-9-8.md:4` defers the SHA to "the session reply" instead of
   naming `c0f3e940`.
5. **Coverage nit.** `MacosLaunchdApi.is_loaded` has no direct test; it delegates to `_loaded`, covered
   only through `write_plist` tests.
6. **UAT style nit.** Two wrapped markers (`TC-9.8-01...md:75` `**Then**`, `:152` `**Given**`) do not end
   their first physical line with two spaces.

Nothing found that breaks an acceptance criterion. The four red mutations, the four green gates, and the
design rows agree.
