# Verification Gap Review — Story 8.6, round 1

Lens: `verification-gap-finder`. Target: `git diff ad65b78..cde9232` on `feat/8-6-one-window-two-tabs`.
Mutation worktree: `/tmp/verify-gap-8-6/repo` at `cde9232`. Driver: `/tmp/verify-gap-8-6/mutate.py`.

Baseline: the whole suite passes at `cde9232` (5,956 tests). Each mutation below was applied alone,
run against the whole suite, and reverted with `git checkout --`.

## Criterion answers

| # | Pinned by | Mutation proof |
| --- | --- | --- |
| 1 | `test_should_open_one_window_when_the_two_tab_settings_are_set` (`test_iterm_view.py:65`) pins `READY` → `OPENED`, one `open_window(ATTACH)` call, the `Labs` placeholder, one settings read. Tab names are pinned outside that test: `Factory` at `test_launch_session_handler.py:168-176` (`new-session … -n Factory`), `Labs` at `test_iterm_view.py:78` (literal). Nothing in the test suite checks "two tabs in one window"; only UAT `TC-8.6-01` does (windows `1`, tabs `2`, screenshot). | `auto_hide` dropped from `READY`, placeholder removed, attach target changed to `factory:Factory`, `FACTORY_TAB` renamed: all KILLED. The rename is killed by the launch-handler test, not by the file the spec names. |
| 2 | All three facts are asserted, at the CLI boundary, on the real `MacosItermApi`: exit `0`, exact printed line (`printed == f"{TABS_NOT_SET}\n"` plus four path substrings), and `["osascript","-e",OPEN_SCRIPT] in argvs` (`test_cli_app.py:649-676`). | Advice returned before `open_window`, and the menu path changed: KILLED. |
| 3 | Call counts, not only text: `mock_iterm.commands == []`, `mock_iterm.settings_reads == 0`, `mock_tmux.placeholders == []` (`test_iterm_view.py:83-97`). The sentence differs by equality to `ALREADY_ATTACHED` and by `result != "Opened the Factory view in iTerm2 (Factory and Labs tabs)."`. | `ALREADY_ATTACHED = OPENED`, and `open_window` called before the return: KILLED. |
| 4 | Floor is pinned from both sides: `3.6.10` → `NOT_SET` and `3.5.10`/`3.0.2`/`2.9` → `NO_SETTING`, plus `TMUX_TABS_SINCE == (3, 6)`. "Still opens" is `mock_iterm.commands == [ATTACH]`; "names the manual step" is the exact sentence. "Never fails" is not run at the CLI for this branch; see Gap 1. | Floor moved to `(3, 7)` and to `(3, 5)`: both KILLED. Manual step removed from the sentence: KILLED. |

Fake check: `FakeIterm` can express an unreadable domain (`ItermTmuxSettings(None, None, None)`, used at
`test_iterm_view.py:142-154`), and the domain-to-settings mapping is unit-tested in
`test_macos_iterm_api.py:149-175`. The fake is not the gap. The gap is that `FakeIterm` defaults to
`TABS_SET` (`test_iterm_view.py:41`), so the one failing-open test runs in the `READY` state only.

## Findings

### Failure reason loses to the old-iTerm2 advice when the open fails

- **Changed surface:** `open_view` puts the state advice after the failure reason (`shared/transports/cli/iterm_view.py:57-64`).
- **Impacted consumer or site:** `celestia open` and `celestia start` (`apps/cli_app.py:428`, `:442`), which print this sentence to the User.
- **Existing test evidence:** `Regression gap`. `test_should_print_attach_command_and_reason_when_iterm2_cannot_open` (`shared/transports/cli/test_iterm_view.py:194`) passes `FakeIterm("iTerm2 is not installed")`, whose settings default to `TABS_SET` (`:41`), so it never reaches the `NO_SETTING` branch. The CLI-level refusal test (`apps/test_cli_app.py:680`) happens to hit `NOT_SET`, so `NO_SETTING` plus a reason is untested. Neither file, nor any other test that imports `ItermTmuxSettings`, covers that pair.
- **Missing verification:** a test that passes a reason with `ItermTmuxSettings(version="3.5.10", …)` and asserts the attach-command sentence, not `TABS_UNSUPPORTED`.
- **Demonstration:** return `TABS_UNSUPPORTED` before the `reason is not None` check (`iterm_view.py:58`). 5,956 tests pass.
- **Consequence:** on iTerm2 below 3.6 with Apple events refused, the CLI prints `Opened the Factory view in iTerm2. This iTerm2 is 3.5.10…` while no window opened, and the real reason is lost.
- **Disposition:** `patch` — parametrize `test_should_print_attach_command_and_reason_when_iterm2_cannot_open` over `READY`, `NOT_SET` and `NO_SETTING` settings.

### A failing prefs or version read would crash `open`, and no test would notice

- **Changed surface:** `MacosItermApi._preferences` and `_version` turn a timeout or `OSError` into "nothing" (`shared/api/impl/macos_iterm_api.py:81`, `:108`), so `open` still opens and exits `0`.
- **Impacted consumer or site:** `celestia open` (`apps/cli_app.py:428`) and `celestia start` (`:442`); criterion 2's "still opens, and exits 0" and criterion 4's "never fails".
- **Existing test evidence:** `Regression gap`. `test_macos_iterm_api.py:135-210` covers only a nonzero `defaults` exit, a non-plist body, a missing app and a clean `plutil` answer. No test makes the fake `Run` raise inside `tmux_settings`. `test_should_answer_the_reason_when_osascript_fails` (`:83-104`) already has the `timeout` and `missing` rows for `open_window`; the same rows are absent here. I searched every test that builds `MacosItermApi`; none raises from `defaults` or `plutil`.
- **Missing verification:** two rows where the fake raises `subprocess.TimeoutExpired` and `FileNotFoundError` from `defaults export` and from `plutil`, asserting `open_tmux_windows_in is None` and `version is None`.
- **Demonstration:** narrow both guards from `except subprocess.TimeoutExpired, OSError:` to `except subprocess.TimeoutExpired:`. 5,956 tests pass. `subprocess.run(["defaults", …])` then raises `FileNotFoundError` out of `tmux_settings()`.
- **Consequence:** `celestia open` leaves through `cli_app.py`'s catch-all (`:446-451`), prints the generic `CF999` response, and exits nonzero. No view opens, so criteria 2 and 4 both fail.
- **Disposition:** `patch` — add the two raising rows to a `tmux_settings` test, in the shape of `test_should_answer_the_reason_when_osascript_fails`.

## Other findings

- `except plistlib.InvalidFileException:` (`shared/api/impl/macos_iterm_api.py:87`) is narrower than its contract ("None when it cannot be read as a plist"). A truncated XML body raises `xml.parsers.expat.ExpatError`, which I reproduced with the real class and `FakeRun`: `ItermTmuxSettings` is not returned; the call raises, and `open` then fails as Gap 2 describes. `plistlib.loads(b"<plist><dict><key>x")` reproduced it. Widen the catch and add a row for it.
- `TmuxCliApi.view_attached()` (`shared/api/impl/tmux_cli_api.py:135`) has no test that calls it: `grep -rn view_attached runtime` shows only the protocol, the call site in `open_view`, and the two fakes. Criterion 3's "nothing new opens" is asserted only with `FakeTmux(attached=True)`; the parse of `list-clients` is unverified in the unit suite and rests on UAT `TC-8.6-03`. The parser predates this Story, so it is not counted as a gap above.
- `test_should_print_both_setting_paths_when_the_version_cannot_be_read` (`test_iterm_view.py:142`) asserts only `result == TABS_NOT_SET`. Its act is the same as the `NOT_SET` test above it, so it adds no branch.
