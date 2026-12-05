# Build report — Story 9.8, every command ends with a sentence

**Branch**: `feat/9-8-commands-end-sentence`, base `main` at `a2ddf5ea`  
**Build commit**: this branch's one build commit (SHA in the session reply)  
**Spec**: `.ai-aftifacts/implementation-artifacts/spec-9-8-every-command-ends-with-a-sentence.md`  
**Phase**: implement only. No VM, no `tests/uat/run/` folder.

## Per file

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/apis/iterm_api.py` | `window_open() -> bool`: a `System Events` probe on the running process, so a check never launches iTerm2. |
| `runtime/celestia/shared/api/impl/macos_iterm_api.py` | `window_open()`; `_run_script` writes the tell block to a 0600 `mkstemp` file under `~/.celestia` (or `script_folder`), runs `osascript <file>`, unlinks it in `finally`; refusal, timeout and missing tool raise `FactoryError(CF613, short cause)` with no stderr or script text; a missing app still returns the reason string. |
| `runtime/celestia/shared/transports/cli/iterm_view.py` | `ViewAnswer(sentence, failed)`; `open_view` judges `iterm.window_open()` instead of `tmux.view_attached()`; a `CF613` from `open_window` becomes a failed answer, every other reason keeps exit 0. |
| `runtime/celestia/apps/cli_app.py` | `open` renders `CF613` on a failed view; `start` uses `_with_view` and does the same while a missing app keeps `Started. Open …` and exit 0; `status` passes launchd and a lazy label. |
| `runtime/celestia/shared/domain/apis/launchd_api.py` | `is_loaded(label) -> bool`. |
| `runtime/celestia/shared/api/impl/macos_launchd_api.py` | `is_loaded` reuses the private `launchctl print` read; an unreadable launchctl answers `True`, so an unknown job keeps `CF601`. |
| `runtime/celestia/shared/transports/cli/runner_commands.py` | `status(runner, launchd, label)`: the runner's live answer wins; `CF601` plus an unloaded job answers `{"state": "stopped", "summary": "Stopped. No Agent runs."}` with exit 0; a loaded job keeps `CF601`; the label is read only after a refusal. |
| `runtime/celestia/shared/api/impl/test_macos_iterm_api.py` | File-based script test, file deletion on failure, short-cause `CF613` cases, four `window_open` cases. |
| `runtime/celestia/shared/transports/cli/test_iterm_view.py` | First failing test (stale client, closed iTerm2), window-open and `CF613` cases; attached cases now use the iTerm2 window. |
| `runtime/celestia/shared/transports/cli/test_runner_commands.py` | Three `status` cases; `FakeLaunchd.is_loaded`. |
| `runtime/celestia/apps/test_cli_app.py` | Status offline case; open and start `CF613` cases; script capture replaces the `-e` assertions. |
| `tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md` | New case, `NOT RUN` (drivable, unscheduled). |
| `tests/uat/test-plan.md` | One row after `TC-9.7-01`. |

## Deviations

1. **Exit code 1, not the plan's 3.** `error-codes.md:61` puts `CF613 VIEW_FAILED` in the `failed` row,
   whose exit code is 1. The design table wins over the plan; the AC asks for the code, not the number.
2. **`LaunchdApi.is_loaded`** is the plan's `launchd.print` probe named as a method; `MacosLaunchdApi`
   already had the private read. No new launchctl call shape.
3. **`tmux.view_attached` is now unused in production.** It stays in `TmuxApi`/`TmuxCliApi` with its
   three tests; deleting it would touch Story 9.7's file and is outside this Story.
4. **Script folder** is `~/.celestia` (or the constructor's `script_folder`) because `open` runs before a
   per-repo `FactoryHome` is resolved. Tests pass `tmp_path`.

## Gates (on the final tree)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6606 passed, 0 failed** in 6 min 17 s |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

**Red before the fix**: `test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists`
failed on the pre-change `open_view` (`AttributeError: 'str' object has no attribute 'sentence'`; the old
path returned `ALREADY_ATTACHED` from `view_attached()`).

**Not proven**: the live `System Events` automation grant, a real 5 s court-stop cadence, a real TCC
refusal. `TC-9.8-01` is `NOT RUN`.
