# Build report — Story 9.8, every command ends with a sentence

**Branch**: `feat/9-8-commands-end-sentence`, base `main` at `a2ddf5ea`  
**Build commits**: `c0f3e940` (build), `4cf437ea` (round 1), round-2 fixes on top (this file's commit); see the spec's `## Fix round 1` and `## Fix round 2`  
**Spec**: `.ai-aftifacts/implementation-artifacts/spec-9-8-every-command-ends-with-a-sentence.md`  
**Phase**: implement only. No VM, no `tests/uat/run/` folder.

## Per file

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/apis/iterm_api.py` | `window_open() -> bool \| None`: a `System Events` probe on the running process, so a check never launches iTerm2; `None` is an unanswered probe, not "no window"; the first probe waits 60 s for the grant, later probes 2 s. |
| `runtime/celestia/shared/api/impl/macos_iterm_api.py` | `window_open()` with a first-60/later-2 bound; `_run_script` writes the tell block to a 0600 `mkstemp` file under `~/.celestia` (or `script_folder`), runs `osascript <file>`, unlinks it in `finally`; refusal, timeout, missing tool and an unwritable folder raise `FactoryError(CF613, short cause)` with no stderr or script text; a missing app still returns the reason string. |
| `runtime/celestia/shared/transports/cli/iterm_view.py` | `ViewAnswer(sentence, failed)`; "already open" needs `window_open() is True` and `view_attached()`; an unanswered probe opens; view-check and placeholder faults become the `CF613` sentence; after an open it waits up to the session wait for the client, so a second open adds no window. |
| `runtime/celestia/apps/cli_app.py` | `open` renders `CF613` and exits 1 on a failed view; `start` keeps `Started.`, its data and exit 0, and adds `CF613: ` and the sentence; `status` passes launchd and a lazy label. |
| `runtime/celestia/shared/domain/apis/launchd_api.py` | `is_loaded(label) -> bool`. |
| `runtime/celestia/shared/api/impl/macos_launchd_api.py` | `is_loaded` reuses the private `launchctl print` read; an unreadable launchctl answers `True`, so an unknown job keeps `CF601`. |
| `runtime/celestia/shared/transports/cli/runner_commands.py` | `status(runner, launchd, label)`: the runner's live answer wins; `CF601` plus an unloaded job answers `{"state": "stopped", "summary": "Stopped. No Agent runs."}` with exit 0; a loaded job keeps `CF601`; the label is read only after a refusal. |
| `runtime/celestia/shared/api/impl/test_macos_iterm_api.py` | File-based script test, file deletion on failure, short-cause `CF613` cases, default folder and unwritable folder, first-60/later-2 probe. |
| `runtime/celestia/shared/transports/cli/test_iterm_view.py` | First failing test (stale client, closed iTerm2), both-signal cases, unanswered probe, client-attach wait, second-open race, view-check and placeholder faults. |
| `runtime/celestia/shared/transports/cli/test_runner_commands.py` | Three `status` cases; `FakeLaunchd.is_loaded`. |
| `runtime/celestia/apps/test_cli_app.py` | Status offline case; open and start `CF613` cases; script capture replaces the `-e` assertions. |
| `tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md` | New case, `NOT RUN` (drivable, unscheduled). |
| `tests/uat/test-plan.md` | One row after `TC-9.7-01`. |

## Deviations

1. **Exit code 1, not the plan's 3.** `error-codes.md:61` puts `CF613 VIEW_FAILED` in the `failed` row,
   whose exit code is 1. The design table wins over the plan; the AC asks for the code, not the number.
2. **`LaunchdApi.is_loaded`** is the plan's `launchd.print` probe named as a method; `MacosLaunchdApi`
   already had the private read. No new launchctl call shape.
3. **`tmux.view_attached` is the second half of "already open"** since round 1; it was kept after the
   first build because deleting it would touch Story 9.7's file.
4. **Script folder** is `~/.celestia` (or the constructor's `script_folder`) because `open` runs before a
   per-repo `FactoryHome` is resolved. Tests pass `tmp_path`.

## Gates (on the final tree)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6624 passed, 0 failed** in 6 min 37 s |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

**Red before the fix**: `test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists`
failed on the pre-change `open_view` (`AttributeError: 'str' object has no attribute 'sentence'`; the old
path returned `ALREADY_ATTACHED` from `view_attached()`).

**Not proven**: the live `System Events` automation grant, a real 5 s court-stop cadence, a real TCC
refusal. `TC-9.8-01` is `NOT RUN`.
