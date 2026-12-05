# Review — Edge Cases Hunter, Round 2, Story 9.8

Object: `git diff c0f3e940..4cf437ea` on `feat/9-8-commands-end-sentence`, with
`git diff a2ddf5ea..4cf437ea` for context.
Lens: path tracer. Scope: changed lines plus the callees they reach; the seven scenarios in the launch
reply. No product file edited.
Result: **1 high, 2 medium, 2 low.** Plus 3 round-1 rows that are still open (listed, not re-audited).

Verification: read the two diffs, `iterm_view.py`, `macos_iterm_api.py`, `macos_launchd_api.py`,
`tmux_cli_api.py` (`view_attached`, `open_placeholder`, `_tmux`), `runner_commands.py` (`stop`, `status`,
`_wait_until_stopped`), `cli_app.py` (`main`, `_with_view`, `_runner_command`), `timings.py`, the five
design rows, the spec and the UAT case. Ran the five touched test files: **200 passed in 3.69 s**. No VM.

## Hunt list — result

| Scenario | Result |
| --- | --- |
| Factory client inside a User window (accepted limit) | Handled as accepted: `window_open() is True and tmux.view_attached()` reads it as open. One sentence names iTerm2 even when the client lives in Terminal; left in the carried table. |
| Two Factory windows | Handled: `-d` detaches the older view by design. No new path. |
| TCC denial | **Not handled:** see N2. A denied or ungranted probe is `None`, and every later `open` opens a window. |
| `launchctl` 113 on a wedged job | Handled for `status` (`_loaded` keeps `CF601` on 113 only for "not loaded"). `bootout` still calls "already gone" a failure: see N4. |
| Script folder that is a file | **Not handled:** see N3. Wrong cause, now pinned by a test. |
| `start` whose view refusal and runner refusal both occur | Cannot occur as stated: `main` opens the view only on `response.status is Status.OK`. A *tmux* failure in the view does occur and still loses the start: see N1. |
| `status` after `stop` during a shutdown | **Not handled for one window:** see N5. |

## Findings

### N1 — A tmux failure inside the view still turns a good `start` into a failed one (high, real, narrow)

- Where: `runtime/celestia/shared/transports/cli/iterm_view.py:82`
  `'    if iterm.window_open() is True and tmux.view_attached():'`
  and `:85` `'    tmux.open_placeholder(LABS_TAB, LABS_PLACEHOLDER)'`.
- Failing scenario: `control.start` answers OK and `start` returns `Started.` with its data. Then
  `view_attached()` runs `tmux list-clients` (`tmux_cli_api.py:231`). A tmux that times out or cannot
  exec raises `FactoryError(UNKNOWN, "tmux list-clients did not run …")` (`tmux_cli_api.py:342`). The
  exception leaves `open_view`, leaves the `try` in `cli_app.py:572`, and is caught at
  `cli_app.py:577` `'    except FactoryError as error:'`, which replaces the whole answer with
  `Response.failure(...)`. The User gets exit 1 and a tmux message, not `Started.` and not the attach
  command. `open_placeholder()` raises the same way through `_checked` when `new-window` fails
  (session gone between `has_session` and the create).
- Why it is real: `_name_tabs`, `_session_missing` and `_tmux_tabs_settings` all guard their tmux calls;
  these two do not. The window between `has_session` and the second call is small, but a `10 s` tmux
  timeout or an `OSError` there is exactly the fault class the round-1 fix (H3/E4) was meant to keep
  away from `start`.
- Smallest fix: guard the two calls in `open_view` the way `_name_tabs` is guarded, and treat failure as
  "not attached" / "no placeholder":

```python
try:
    attached = tmux.view_attached()
except (FactoryError, OSError):
    attached = False
if iterm.window_open() is True and attached:
    ...
try:
    tmux.open_placeholder(LABS_TAB, LABS_PLACEHOLDER)
except (FactoryError, OSError):
    pass
```

### N2 — An unanswerable probe is `None` on every call, so every `open` opens and every old view dies (medium, real)

- Where: `runtime/celestia/shared/api/impl/macos_iterm_api.py:67-73`
  `'            completed = self._run_script(WINDOW_PROBE_SCRIPT, ITERM_PROBE_TIMEOUT.total_seconds())'`
  and `:68-69` `'        except FactoryError:'` / `'            return None'`.
  Timeout: `runtime/celestia/shared/domain/constants/timings.py:143`
  `'ITERM_PROBE_TIMEOUT = timedelta(seconds=2)'`.
- Failing scenario, two paths, same result:
  1. **No Accessibility trust.** `count of windows of process "iTerm2"` is System Events UI scripting and
     needs the calling app in Privacy & Security → Accessibility, not only the Automation grant the
     design names (`03-ingress-api/user-control.md:27`, "once … to read `System Events`"). Without it
     `osascript` exits 1719, `_run_script` raises `REFUSED`, and every probe answers `None`.
  2. **First-run prompt.** The first probe raises the Automation prompt; the bound is 2 s, shorter than
     a person reads the dialog, so the process is killed before the answer.
- Consequence: `open_view` treats `None` as "open" (`iterm_view.py:82`, `is True`), so `celestia open`
  opens one window on **every** run even when the Factory view is live, and `attach -d` detaches the
  previous client, leaving a dead iTerm2 window. `celestia start` does the same on each start. The
  `ALREADY_ATTACHED` sentence becomes unreachable for that User, and the design's First-run row promises
  a grant the code never gets.
- Why it is real: the spec's own "Not proven" line says the live `System Events` grant was never tried.
  The chosen half of round-1 H2 (`None` instead of `False`) fixes the wrong "already open", but keeps the
  dead-window loop H2 named, because `None` can never satisfy `is True`.
- Smallest fix: get the app-running fact without TCC and let it stand in for an unknown probe, which
  keeps AC-9.8-3 (app closed → open) and E1 (no client → open):

```python
window = iterm.window_open()              # True / False / None
app_runs = iterm.app_running()            # pgrep -x iTerm2, no TCC
if (window is True or (window is None and app_runs)) and tmux.view_attached():
    return ViewAnswer(_after(ALREADY_ATTACHED, state, settings))
```

  Also name the Accessibility grant in `user-control.md`'s First-run row.

### N3 — A script file that cannot be written still answers "osascript did not run", and a new test pins it (medium, real, narrow)

- Where: `runtime/celestia/shared/api/impl/macos_iterm_api.py:109-110`
  `'        except OSError:'` / `'            raise FactoryError(ErrorCode.VIEW_FAILED, DID_NOT_RUN) from None'`
  and `:116-117` (the write case). Pinned by
  `runtime/celestia/shared/api/impl/test_macos_iterm_api.py:192`
  `'    assert raised.value.message == "osascript did not run"'`.
- Failing scenario: `~/.celestia` is read-only, the home is on a read-only mount, the disk is full, or
  `~/.celestia` is a regular file (the new test's own arrange). `osascript` is never attempted; `open`
  answers `CF613` `(osascript did not run)` and exit 1, so the User checks automation permissions. The
  probe answers `None` for the same failure (`window_open` swallows the error), so the two causes are
  indistinguishable.
- Why this is a wrong fix, not a carried row: round-1 E3 asked for a fourth fixed cause. The diff added
  the test but kept `DID_NOT_RUN`, so the test certifies the false cause. The design's Failure row lists
  only "refused / timeout / did not run", so the sentence is now false by its own definition.
- Smallest fix: `SCRIPT_NOT_WRITTEN = "the view script could not be written"`, raise it from both
  `except OSError` blocks, assert it at `test_macos_iterm_api.py:192`, and add the cause to
  `04-egress-api/macos-host.md`'s Failure row.

### N4 — `bootout` calls "already unloaded" a failure, so a second `stop` exits 1 after a clean stop (low, real, narrow; pre-existing code, r2 context)

- Where: `runtime/celestia/shared/api/impl/macos_launchd_api.py:169-177`
  `'        completed = self._launchctl("bootout", service)'` … `'            raise FactoryError('`
  `'                ErrorCode.RUNNER_UNAVAILABLE,'`.
- Failing scenario: two `celestia stop` calls (two terminals, or a retry after a timeout) both wait on
  the same shutdown. Both get `state: stopped` from the runner. The first `bootout` unloads the job; the
  second `launchctl bootout` answers a nonzero ("Could not find service" / "No such process") and `stop`
  returns `CF601` with `launchd did not unload the Factory runner` and exit 1 — while the Factory is
  stopped and the other terminal printed `Stopped. No Agent runs.`. The r2 rule now says 113 is "not
  loaded"; `bootout` does not use that rule.
- Why real: `stop` already handles a runner that answers nothing as a slow poll, but not a job that is
  already gone. Trigger is a parallel or retried stop; the window is real.
- Smallest fix: "already gone" satisfies the goal.
  `if completed.returncode != 0 and self.is_loaded(label): raise ...` — `is_loaded` keeps an unknown
  launchd a `CF601`, so a wedged job is still an error.

### N5 — `status` in the last seconds of a shutdown says "The Factory runner is not running" with exit 1 (low, real, narrow)

- Where: `runtime/celestia/shared/transports/cli/runner_commands.py:285-290`
  `'        if launchd.is_loaded(label()):'` / `'            return response'`
  against `stop` at `:256-263`, which boots the job out **after** the runner answered `stopped`.
- Failing scenario: the runner sets `state: stopped` and its socket closes; `stop` then calls
  `launchd.bootout`, whose `_wait_until_unloaded` may poll for up to 5 s. A `celestia status` in that
  window sees a refused socket and a job launchd still prints (`is_loaded` True), so it keeps the
  `CF601` "The Factory runner is not running" answer with exit 1 — seconds after another terminal said
  `Stopped. No Agent runs.` and exit 0. A script that polls `status` reads stop as a crash.
- Why real: the design row covers "starting or wedged", not "stopping"; the two states are opposite for
  this decision. The UAT scenario 2 runs only after `stop` returns, so it cannot see this.
- Smallest fix: when the socket refuses and the job is loaded, read `registry/stop.json`; a stop that
  says `stopping`/`stop` mode answers `state: "stopping"` with exit 0 instead of `CF601`.

## Carried from round 1 — still open, not re-audited

| Row | Where | Why still open |
| --- | --- | --- |
| E5 low — `status --json` shape | `runner_commands.py:290` `'    return Response.ok(ErrorCode.OK.message, {"state": "stopped", "summary": HEADLINES["stopped"]})'` | Still two keys against the presenter's eight; the new UAT case reads only `state`/`summary`. |
| E6 low — status outside a checkout | `cli_app.py:215` `'        return status(runner, launchd, lambda: runner_label(repo()))'` | With `FACTORY_HOME` set and cwd outside a repo, `repo()` raises and the answer stays `CF601`; the r2 spec dropped the "works outside a checkout" sentence instead of fixing it. |
| E8 low — iTerm2 outside `/Applications` | `macos_iterm_api.py:64-65` `'        if not self._app.exists():'` / `'            return False'` | Unchanged; with the new `is True` gate a Setapp iTerm2 opens no view and `open_window` says "not installed". |
| Accepted limit, one sentence | `iterm_view.py:21` `'ALREADY_ATTACHED = "The Factory view is already open in iTerm2, so nothing new was opened."'` | A `-CC` client in Terminal.app plus any iTerm2 window reads as open; the sentence names the wrong app. Low; accepted, but the sentence could drop "in iTerm2". |

## Deletion check

`_with_view` removed `Response.failure(VIEW_FAILED)` and the window-only guard. Both are retired on
purpose and the design rows were updated in the same diff; no orphan found. `tmux.view_attached` gained
its production caller, which closes round-1 E7.
