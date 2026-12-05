# Review — Edge Cases Hunter, Round 1, Story 9.8

Object: `git diff a2ddf5ea..c0f3e940` on `feat/9-8-commands-end-sentence`.
Lens: path tracer. Scope: changed lines only, plus callees they call.
Result: 1 high, 3 medium, 4 low.

## Findings

### E1 — Any iTerm2 window counts as "the Factory view is already open" (high, real)

- Where: `runtime/celestia/shared/api/impl/macos_iterm_api.py:25`
  `'        return (count of windows of process "iTerm2") > 0\n'`
  and `runtime/celestia/shared/transports/cli/iterm_view.py:78-79`
  `if iterm.window_open():` / `return ViewAnswer(_after(ALREADY_ATTACHED, state, settings))`
- Failing scenario: The User keeps iTerm2 open for their own shell (the common case). `celestia start`
  or `celestia open` sees one window, answers "The Factory view is already open in iTerm2, so nothing
  new was opened.", and never creates the Factory and Labs tabs. The tmux session `factory` exists and
  has no client. Exit 0. The User has no view and no way to tell why.
- Why the old check was removed: `tmux.view_attached()` answered "already open" for a stale control
  client after iTerm2 closed. The new probe fixes that case and adds the inverse false positive.
- Smallest fix: decide "already open" only when both facts hold, which keeps the stale-client fix:
  `if iterm.window_open() and tmux.view_attached():`
- Note: `test_should_say_the_view_is_already_there_when_an_iterm2_window_is_open` encodes the
  false positive (`FakeTmux()` has no client, `window=True`).

### E2 — The window probe can block 60 s on a TCC prompt, then another 60 s (medium, real)

- Where: `runtime/celestia/shared/api/impl/macos_iterm_api.py:67` (`self._run_script(WINDOW_PROBE_SCRIPT)`)
  and `:85` (`timeout=OSASCRIPT_TIMEOUT.total_seconds()`).
- Failing scenario: `WINDOW_PROBE_SCRIPT` sends an Apple event to System Events. The first run shows the
  macOS "wants to control System Events" TCC dialog. `osascript` waits for the answer; the call is
  killed at 60 s, `window_open` swallows the `CF613`, and the open script then waits again. `celestia
  open` or `celestia start` can stay silent for up to 120 s. Over SSH or with the dialog behind another
  window, nobody can answer it. NFR-7 and the Story's "never looks broken" both fail on this path.
- Smallest fix: give the probe its own short bound, e.g. `_run_script(script, timeout=5)`, and keep 60 s
  for `open_window`. A probe that times out then means "unknown, open the window", not a 60 s stall.

### E3 — A script file that cannot be written reports "osascript did not run" (medium, real)

- Where: `runtime/celestia/shared/api/impl/macos_iterm_api.py:106-107` and `:112-114`
  `raise FactoryError(ErrorCode.VIEW_FAILED, DID_NOT_RUN) from None`
- Failing scenario: `~/.celestia` is read-only, the home is on a read-only mount, or the disk is full.
  `mkstemp` (or `write`) fails; the answer is "Open the Factory view with: … (osascript did not run)."
  `osascript` was never tried and the real cause is a write failure. In `window_open` the same error is
  swallowed as "no window", so `open` tries again and fails with the same wrong cause.
- Smallest fix: add a fourth fixed cause, e.g. `SCRIPT_NOT_WRITTEN = "the view script could not be
  written"`, and raise it from `_write_script` in both `except OSError` blocks.

### E4 — A refused view during `start` throws away the start's answer (medium, real)

- Where: `runtime/celestia/apps/cli_app.py:347-348`
  `return Response.failure(ErrorCode.VIEW_FAILED, view.sentence)`
- Failing scenario: `celestia start` loads the job and `control.start` answers OK. The view is then
  refused (E1/E2 path or a real automation refusal). The response becomes CF613 with no `data`, stdout
  is only "Open the Factory view with: …", and the exit code is 1. The Factory did start. The User and
  any script read this as "start failed". The docstring on `:346` says "nothing else is lost".
- Smallest fix: keep the start's data: `return Response(ErrorCode.VIEW_FAILED, view.sentence,
  response.data)`, so `--json` still carries the start result and `summary` only changes for humans.

### E5 — `status --json` changes shape when the Factory is stopped (low, real)

- Where: `runtime/celestia/shared/transports/cli/runner_commands.py:290`
  `return Response.ok(ErrorCode.OK.message, {"state": "stopped", "summary": HEADLINES["stopped"]})`
- Failing scenario: every live `control.status` answer carries `state`, `summary`, `agents`,
  `budget_used`, `open_escalations`, `guard`, `health_problems`, `runtime_sha`
  (`status_presenter.py:48-57`). The fabricated stopped answer carries two keys. A `--json` reader that
  reads `data.budget_used` or `data.agents` works against a running Factory and fails against a stopped
  one.
- Smallest fix: emit the same empty fields as the presenter, or build from
  `FactoryStatusPresenter.of("stopped", HEADLINES["stopped"], [])` and keep the headline sentence.

### E6 — A stopped Factory outside a checkout still answers CF101/CF601 (low, real)

- Where: `runtime/celestia/apps/cli_app.py:211` (`home = factory_home(environment, repo)`) and
  `:215` (`lambda: runner_label(repo())`), plus `runner_commands.py:288-289`.
- Failing scenario: The User runs `celestia status` from `~`. `factory_home` calls `repo()`, which raises
  CF101 "Run celestia inside the product repo". With `FACTORY_HOME` set but cwd outside the repo, the
  label raises and `status` keeps CF601. Neither answer is "stopped". The spec says "`celestia status`
  still works outside a checkout"; the code makes the launchd read impossible there.
- Smallest fix: make the label optional (`Callable[[], str | None]`), or derive the label from the
  loaded plist under `~/Library/LaunchAgents` when `repo()` refuses, and answer `stopped` then.

### E7 — `view_attached` has no production caller after this diff (low, real)

- Where: `runtime/celestia/shared/domain/apis/tmux_api.py:40`, `runtime/celestia/shared/api/impl/tmux_cli_api.py:225`
  (`def view_attached(self) -> bool:`), and its two API tests.
- Failing scenario: none at runtime. The interface, its implementation and its tests still exist, but
  `iterm_view.py` no longer calls them. This is the removed guard that caused E1. It is also the
  smallest fix material for E1.
- Smallest fix: use it in E1's guard, or delete the protocol entry, the implementation and its tests.

### E8 — iTerm2 outside `/Applications` looks uninstalled (low, theoretical)

- Where: `runtime/celestia/shared/api/impl/macos_iterm_api.py:52-53` and `:64-65`
  (`if not self._app.exists(): return "iTerm2 is not installed"` / `return False`).
- Failing scenario: iTerm2 is running from `~/Applications` (or a Setapp path). The probe returns False
  and `open_window` says "iTerm2 is not installed", although `osascript` would find the running app by
  name. The gate existed before for `open_window`; the new probe now gates the window check too.
- Smallest fix: keep the gate for the probe, but let `window_open` and `open_window` try `osascript`
  once and treat "can't find application" as not installed.

## Hunt list — checked, handled

| Scenario | Result |
| --- | --- |
| iTerm2 not installed | Handled: `window_open` False without `osascript`, `open_window` returns the reason, exit 0 (design Failure row). |
| iTerm2 running with zero windows | Handled: probe answers `false`, window opens. |
| Stale tmux client, no iTerm2 | Handled: window probe is False, so the window opens; `-d` detaches the stale client. |
| TCC prompt | Not handled as a decision: see E2. |
| AppleScript timeout | Handled: `CF613` with one sentence, `failed=True`, exit 1. Worst case doubles through the probe (E2). |
| Stop that takes 192 s | No finding: `STOP_WAIT` is 205 s (180+10+15), so this stop finishes with `Stopped. No Agent runs.` and exit 0. |
| Stop killed by the User | No diff line changes `stop`. `KeyboardInterrupt` leaves the job loaded; the runner still answers `stopping`/`stopped`, so the new `status` does not report a false "stopped". Out of scope for this lens. |
| Status while the runner is starting | By design: the job is loaded, the socket is not, so `CF601` stays. The message says "not running"; no false "stopped". |
| Status with a loaded job, dead process | By design: `is_loaded` True keeps `CF601`; `launchctl` that cannot run also answers True (conservative). |
| Script file cannot be written | Fails safely but with the wrong cause: E3. |

## Verification basis

Read: the full diff, `macos_iterm_api.py`, `macos_launchd_api.py`, `iterm_view.py`,
`runner_commands.py` (`status`, `stop`, `_wait_until_stopped`), `cli_app.py` (`_runner_command`, `main`,
`_with_view`), `status_summary.py`, `status_presenter.py`, `factory_status_presenter.py`, `response.py`,
`error_codes.py`, `timings.py`, the spec and `epics.md:2403-2422`. No product file edited.
