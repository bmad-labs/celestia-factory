# Blind Hunter review — Story 8.6, round 1

Lens: `blind-hunter`. Model `deepseek-v4.1-flash`, effort `high`.
Target: `git diff ad65b78..cde9232` on `feat/8-6-one-window-two-tabs` (one commit, `cde9232`).
Scope: the diff, the Story spec, the four UAT cases, `epics.md:2150-2169`, D26.
No edit made. No VM started. Nothing left running.

Method: read the diff and its tests; ran the four changed test files
(`111 passed in 1.72s`); reproduced two paths on the host with the real `MacosItermApi` and a `FakeRun`;
read the iTerm2 defaults source for `OpenTmuxWindowsIn` (mode `2` confirmed) and `AutoHideTmuxClientSession`
(default NO, so absent = not set is right). Full suite and UAT were not rerun.

| Severity | Count |
| --- | --- |
| High | 1 |
| Medium | 3 |
| Low | 4 |

## High

- **H1** `runtime/celestia/shared/api/impl/macos_iterm_api.py:86-88` — `preferences = plistlib.loads(completed.stdout.encode())` guarded only by `except plistlib.InvalidFileException:`; a truncated or corrupt XML answer raises `xml.parsers.expat.ExpatError` (a bad `<integer>` raises `ValueError`, a bad `<date>` `AttributeError`), `open_view` does not catch it, and because the read at `iterm_view.py:56` runs before `open_window` at `:57` the view never opens and `cli_app.py:445` answers `CF999` (exit 1). This breaks AC2 and AC4 ("still opens the view", "never fails") and the spec's "every path exits 0" (`spec-8-6-one-window-two-tabs.md:20`); reproduced: truncated export → `ExpatError`, `osascript` never called. Fix: make `tmux_settings()` total — catch `Exception` (or `InvalidFileException` + `ValueError` + `ExpatError` + `AttributeError`) in `_preferences` and around both reads, and add a truncated-plist regression test.

## Medium

- **M1** `runtime/celestia/shared/transports/cli/iterm_view.py:53-54` — `if tmux.view_attached(): return ALREADY_ATTACHED` trusts a check that answers true for any control-mode client (`tmux_cli_api.py:137-138`), not for an iTerm2 window holding `Factory` and `Labs`; a `tmux -CC` client in a plain terminal (exactly what the TABS_NOT_SET sentence tells the User to start, see L2) makes the next `celestia open` say "already open in iTerm2" and open nothing, and the same answer is given when the visible tabs are gone but the auto-hidden client session lives on. Fix: require the session's `Factory` and `Labs` windows (the existing `_has_window`) before answering `ALREADY_ATTACHED`, or ask iTerm2 for its windows.
- **M2** `tests/uat/testcases/TC-8.6-01-two-tabs-in-one-window.md:83` — `verify: ... tc-8601-windows.txt prints '1'` (same absolute count in `TC-8.6-03-...md:66`); the Given never establishes that iTerm2 has zero windows before `celestia open`, and `create window` (`macos_iterm_api.py:35`) always adds one, so a window iTerm2 opens at startup or restores after the preceding `quit` makes the count `2` and the case fails while the product is right. Fix: record `count windows` before `celestia open` and assert the count rose by one (and the tab count by two), or close and verify zero windows before the run.
- **M3** `runtime/celestia/shared/transports/cli/iterm_view.py:24` — `f"Then run: {ATTACH_COMMAND}."` is printed after `open_window` already succeeded, yet running that command in a normal terminal starts a control client (`-CC`) that prints protocol bytes, and `-d` detaches the view just announced; it also creates the control client that turns the next `open` into M1. The text is mandated by the spec (`spec:55-67`) and D26, so the fix is a `bmad-correct-course` correction (tell the User to close the view and run `celestia open`, or use iTerm2's tmux menu), not a code edit alone.

## Low

- **L1** `runtime/celestia/shared/api/impl/tmux_cli_api.py:137` — `self._tmux("list-clients", "-F", CLIENT_FORMAT)` is not scoped to the session; a control client attached to another session on the `celestia` socket suppresses the view and yields `ALREADY_ATTACHED`. Fix: `-t SESSION` (`factory`).
- **L2** `runtime/celestia/shared/transports/cli/iterm_view.py:56` — `settings = iterm.tmux_settings()` runs before `open_window` and reuses `OSASCRIPT_TIMEOUT` (60 s, `macos_iterm_api.py:78,105`) twice, so a wedged `cfprefsd` or `plutil` delays the window and the `celestia start` summary by up to 120 s beyond today's worst case. Fix: read after `open_window` (the sentence needs the pair only after a successful open) or use a short read timeout.
- **L3** `runtime/celestia/shared/api/impl/macos_iterm_api.py:76-86` — `defaults export` stdout is captured as UTF-8 text with `errors="replace"` and re-encoded before `plistlib.loads`; a binary plist or a non-UTF-8 byte becomes U+FFFD and parses as invalid, giving a silent `None` and a false `TABS_NOT_SET`. Fix: capture bytes (no text mode) and pass them straight to `plistlib.loads`.
- **L4** `tests/uat/testcases/TC-8.6-03-a-second-open-opens-nothing.md:10-11` — claims "It makes the session itself when that view is gone, so it can also run alone", but the Given only lists clients and creates no view, so the first Then fails when the case runs alone. Fix: add a `celestia open` + wait-for-control-client step, or drop the claim and require TC-8.6-01/-02.

## Probes cleared

- No iTerm2 prefs: measured `defaults export com.googlecode.iterm2.doesnotexist -` → exit 0 and `<dict/>`; `_preferences` returns `{}`, both keys `None`, `NOT_SET`, exit 0. Huge prefs: one uncapped read under the 60 s timeout; no defect.
- Non-plist text: `InvalidFileException` is caught; truncated XML is H1.
- Version: `plutil` missing or failing → `None` → `NOT_SET` (no crash); `3.7.3beta` → `(3, 7)`, no false "too old"; app moved → `open_window` returns the reason first, so no advice is printed.
- Session wait order: wait first (`iterm_view.py:50`), read second (`:56`), window third (`:57`); only the exception path (H1) and latency (L2) are findings.
- Dead view with the client gone: `list-clients` is empty, `view_attached` false, a window opens — handled. Dead-looking view with a surviving client is M1.
- Two attached clients, one control-mode and one not: any control client answers `ALREADY_ATTACHED`; correct only if that client is the iTerm2 view (M1, L1).
- `Labs` placeholder: written at `iterm_view.py:55` on the only path that opens a window; `ALREADY_ATTACHED` and the session-missing path open no window, so the invariant holds.
- Settings read as READY while iTerm2 ignores them (changed after launch, custom prefs folder): `OPENED` then claims two tabs. The custom-folder case is explicitly deferred in the spec; accepted, no finding.

## Measured, not code

- `defaults export` for a missing domain exits **0** with an empty `<dict/>`; `test_macos_iterm_api.py:151` fakes exit 1, so the branch it names is not the real one (the result is the same, so no false pass).
- `plutil -extract CFBundleShortVersionString raw -o - <app>/Contents/Info.plist` works as written (checked on Terminal.app, prints `2.15`).

## Not verified

The spec has no `## Verification` section, and all four UAT cases are `NOT RUN`. AC1 (two tabs in one window), AC3 (a second open adds nothing) and AC4 (old iTerm2) have unit evidence for the sentences only; their live behaviour is unproven until the VM run. AC2's live path is also unproven, and H1 shows its "never fails" half is not held by the current tests.
