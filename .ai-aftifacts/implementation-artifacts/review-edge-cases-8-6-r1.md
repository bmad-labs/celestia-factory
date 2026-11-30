# Edge cases — Story 8.6, round 1

Lens: Edge Cases Hunter. Scope: `git diff ad65b78..cde9232` on `feat/8-6-one-window-two-tabs`
(head `cde9232`, "feat(view): open one window with two named tabs"). Target: Story 8.6 acceptance
criteria 1-4 (`epics.md:2158-2169`, FR-45) and D26 (`designs/README.md:237`).

Method: read the diff and every file it reaches (`iterm_view.py`, `macos_iterm_api.py`,
`tmux_tabs.py`, `tmux_cli_api.py:135-138`, `cli_app.py:419-437,440-447`), then probed the real code
without editing it: called the host's real `MacosItermApi().tmux_settings()` (read-only), ran
`tmux_tabs_state` on the corner values, and fed `FakeRun` a truncated XML plist through
`open_view`. Ran the three touched test modules (48 pass). No VM, no runner, nothing left running.

Host measurement, read-only: iTerm2 3.6.10 is installed here and `tmux_settings()` answers
`version='3.6.10', open_tmux_windows_in=0, auto_hide_client_session=False`, so the real read works
and the 3.6.10 row label in `TABS_NOT_SET` applies on this Mac.

## Corners asked

| Corner | Answer |
| --- | --- |
| `OpenTmuxWindowsIn = 0` | Answered. `0` is an `int`, so `NOT_SET` and the generic path prints; no mode name is needed. Verified. |
| `OpenTmuxWindowsIn` as the string `"2"` | **Not answered** (F3). `isinstance("2", int)` is false, so the pair reads as absent and the CLI advises a fix for a setting iTerm2 honours. |
| `AutoHideTmuxClientSession` present but `false` | Answered. `is True` fails, `NOT_SET`, advice. Verified. |
| Prefs domain empty, or only unrelated keys | Answered. `{}` → both `None` → `NOT_SET`; iTerm2's own defaults are `0` / `NO` (`report-correct-course-epic-8.md:90`), so the advice is right. |
| App under another path | **Not answered** (F5), pre-existing: `open_window` says "iTerm2 is not installed" for an app at `~/Applications`, and the new guards at `:70` and `:96` repeat the same path. |
| App absent, session present | Answered: session gate passes, placeholder is made, `open_window` returns `(iTerm2 is not installed)`, exit 0. |
| Version exactly `3.6` | Answered: `(3, 6)` is not `< (3, 6)`, so `NOT_SET` — right, the rows exist. Verified. |
| Version exactly `3.5.99` | Answered: `(3, 5) < (3, 6)` → `NO_SETTING`, `TABS_UNSUPPORTED` naming `3.5.99`. Verified. |
| Attached view while the pair is off | **Not answered** (F1): `ALREADY_ATTACHED` wins and the path is never printed. The same early return also skips the `Labs` placeholder (F4). |
| `celestia start` with `open_iterm_on_start = false` | Correct, not a gap: the key says "do not open a view", so there is nothing to advise about; `celestia open` (`cli_app.py:419-420`) is not gated by the key, so the advice stays reachable. |
| Session present, no `Labs` window yet | Answered on the normal path: `open_placeholder` (`iterm_view.py:55` → `tmux_cli_api.py:105-109`) makes it before the attach. Broken only on the attached path (F4). |
| Bundle version edited by `TC-8.6-04` — anything cached? | Answered: nothing caches it. `_version` runs `plutil` on every `tmux_settings()` call, and the case reads the edited value before `open`. No `functools.cache`, no process reuse. The case's own weak point is F8/F10. |

## Findings

Highest: F1. Once a view is attached, `celestia open` answers `ALREADY_ATTACHED` and never reads the
pair, so the one state where the user must fix iTerm2 and detach is the one state that names nothing.
The Story's own case (`TC-8.6-02`) has to quit iTerm2 to observe the advice.

1. **F1 · high** — `runtime/celestia/shared/transports/cli/iterm_view.py:53-54`:
   `if tmux.view_attached(): return ALREADY_ATTACHED` runs before `settings = iterm.tmux_settings()`
   (`:56`). With the pair off and a view already attached, the CLI prints
   "The Factory view is already open in iTerm2, so nothing new was opened." and no setting path.
   The user who followed the advice and changed the setting gets the same sentence, because iTerm2
   applies the pair only to a new attachment — the fix needs a quit and a reopen, and nothing says so.
   `test_iterm_view.py:96` asserts `settings_reads == 0`, so the silence is deliberate. Fix: read the
   settings on the attached path too and append `TABS_NOT_SET` (or `TABS_UNSUPPORTED`) to
   `ALREADY_ATTACHED` when the state is not `READY`, with the two extra subprocess calls accepted.

2. **F2 · medium** — `runtime/celestia/shared/api/impl/macos_iterm_api.py:87`: `except
   plistlib.InvalidFileException` does not cover the second parse failure. A truncated XML answer
   raises `xml.parsers.expat.ExpatError`, which escapes `tmux_settings()`, `open_view()` and lands in
   `cli_app.py:445` as `CF999` with exit 1. Verified with `FakeRun` and a cut-off plist:
   `open_view RAISED: xml.parsers.expat.ExpatError`. That breaks D26's "every path exits 0" and the
   `CF999` message points at a runner log that a CLI-only call never writes. Fix:
   `except (plistlib.InvalidFileException, xml.parsers.expat.ExpatError):`.

3. **F3 · medium** — `runtime/celestia/shared/api/impl/macos_iterm_api.py:61`:
   `mode if isinstance(mode, int) and not isinstance(mode, bool) else None`. `defaults write
   com.googlecode.iterm2 OpenTmuxWindowsIn 2` (no `-int`, the common recipe) stores `<string>2</string>`;
   iTerm2 reads the key through `integerForKey:` and honours it, the CLI reads `None` and prints
   `TABS_NOT_SET` for a pair that works. Verified: `tmux_tabs_state(ItermTmuxSettings("3.7.3", None,
   True))` → `not-set`. The same fold hits `-float 2`. Fix: accept a digits-only string
   (`int(mode)` when `isinstance(mode, str) and mode.strip().isdigit()`), or normalise with
   `str(mode) == "2"` in the rule.

4. **F4 · medium** — `runtime/celestia/shared/transports/cli/iterm_view.py:53` against the comment at
   `:32` ("the view always has both groups"): the attached early return also skips
   `tmux.open_placeholder(LABS_TAB, ...)` at `:55`. The CLI's own fallback sentence tells the user to
   run `tmux -L celestia -CC attach -d -t factory` by hand; a user who does that first attaches without
   a `Labs` window, and every later `celestia open` answers `ALREADY_ATTACHED`, so the tab never
   appears. Fix: move the placeholder above the attached check (it is idempotent,
   `tmux_cli_api.py:107`).

5. **F5 · low** — `runtime/celestia/shared/api/impl/macos_iterm_api.py:29` (pre-existing) with the new
   guards at `:70` and `:96`: `ITERM_APP = Path("/Applications/iTerm.app")` is the only path, so an app
   installed elsewhere answers "iTerm2 is not installed" and no version is read. The prefs domain would
   still export, so the guard is stricter than the data. Not a diff regression; named because the diff
   adds two more copies of the assumption. Fix: take the app path from `defaults read
   com.googlecode.iterm2` / a config value, or drop the `_app.exists()` guard on `_preferences`.

6. **F6 · low** — `runtime/celestia/shared/domain/types/iterm_tmux_settings.py:8-9`: "the answer is
   not 'off' but 'unknown'; the rule keeps the two apart". The rule does not:
   `tmux_tabs.py:30` requires `is True`, so `None` and `False` give the same `NOT_SET` sentence. The
   behaviour is right only because iTerm2's own defaults are `NO` and `0`; the docstring would mislead
   the next change (for example a default-folder or custom-folder read). Fix: say "unknown is treated as
   not set, because iTerm2's own default for both keys is off".

7. **F7 · low** — `runtime/celestia/shared/transports/cli/iterm_view.py:29`: "Update iTerm2 to 3.7 or
   later" against `TMUX_TABS_SINCE = (3, 6)` at `tmux_tabs.py:15` and D26's documented 3.6.10 labels.
   A 3.5 user is sent one major higher than the floor the rule and the sentence itself name. Safe, but
   the two statements disagree. Fix: "Update iTerm2 to 3.6.10 or later".

8. **F8 · low** — `tests/uat/testcases/TC-8.6-04-iterm2-without-the-setting.md:29-33`: unlike `-01`
   (`ALREADY_ATTACHED`) and `-02` (`TABS_NOT_SET`), this case has no "the checkout carries this Story"
   precondition. A stale guest checkout prints the old `OPENED` sentence and the case fails on the grep
   instead of naming the cause. It cannot pass wrongly. Fix: add the `grep -c "TABS_UNSUPPORTED"`
   precondition.

9. **F9 · low** — `runtime/celestia/shared/domain/rules/tmux_tabs.py:30-31`: `READY` is decided before
   the version check, so an iTerm2 below 3.6 whose two keys were written by hand (a web recipe, a
   restored prefs file) answers `OPENED` — "Factory and Labs tabs" for an app the repo says has no such
   row. Verified: `tmux_tabs_state(ItermTmuxSettings("3.5.99", 2, True))` → `ready`. Fix: take the
   version first and answer `NO_SETTING` when it is below the floor, whatever the keys hold.

10. **F10 · low** — `tests/uat/testcases/TC-8.6-02-setting-path-when-the-pair-is-off.md:82-83` and
    `TC-8.6-04-iterm2-without-the-setting.md:89-90`: "the view did open anyway" reads
    `tc-*-windows.txt` and accepts "at least `1`", but the case itself runs `open -a iTerm` in the
    Given step, which already leaves one window. The check passes when the CLI opened nothing. `-01`
    is sound because it needs two tabs in window 1. Fix: write the count before `open` and require
    `before + 1`.

## Deletion check

The diff replaces the attached-path `return OPENED` with `ALREADY_ATTACHED`, the success return
`OPENED` with a three-way branch, and adds `tmux_settings` to the protocol and to the fake. The only
contract that changed is the sentence a user sees (intended, AC3). No orphaned reference: both call
sites of `open_view` (`cli_app.py:420,437`) go through the same function, and every `ItermApi`
implementer in the tree implements `tmux_settings` (`macos_iterm_api.py:54`,
`test_iterm_view.py:45`, `test_cli_app.py:85`). The lost behaviour is "advice on an attached view",
reported as F1, and "placeholder on an attached view", reported as F4.

## Not verified

- No UAT case was run; the VM stayed off. This review is static plus host-side probes.
- Whether iTerm2 3.5.x really lacks the pair (F9) is not settled by the repo; only the 3.6.10 and
  3.7.x labels are evidenced.
- Whether iTerm2 coerces a string `"2"` through `integerForKey:` (F3) is inferred from the key's
  integer type, not measured on the guest.
- The corrupt-prefs path (F2) was reproduced with a fake `defaults`, not with a real truncated export.
