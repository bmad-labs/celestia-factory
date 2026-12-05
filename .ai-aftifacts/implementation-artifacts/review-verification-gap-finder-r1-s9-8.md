# Review — Verification Gap Finder, round 1, Story 9.8

Object: `git diff a2ddf5ea..c0f3e940` on `feat/9-8-commands-end-sentence` (one commit, `c0f3e940`).
Story: `epics.md:2403-2422`, CAP-8; spec `spec-9-8-every-command-ends-with-a-sentence.md`.

## Verification performed

- Read the diff, the spec, the build report, `epics.md:2403-2422`, `macos-host.md:22-31`,
  `user-control.md:26`, `error-codes.py:252-258`, and every test the spec's AC map names.
- `pytest` on the four touched test files: **168 passed** in 2.02 s.
- `pytest --collect-only -q`: **6606 tests collected**, so the record's "6606 passed" count matches the
  tree. The full suite was not re-run here (6 min).
- `git show a2ddf5ea:.../test_runner_commands.py` confirms the AC-1 cadence tests pre-exist the diff.

## AC to test

| AC | Test | Result |
| --- | --- | --- |
| 9.8-1 | `test_runner_commands.py:613,649,680` (gaps inside 5 s) and `:776` (exact sentence, exit 0); CLI `test_cli_app.py:1041,1383` | Covered. The stop code is unchanged by this diff; the tests exist at baseline. |
| 9.8-2 | `test_runner_commands.py:523,542,556`; `test_cli_app.py:380` | Covered for the fake `LaunchdApi`; the real adapter rule has no test (finding 2). |
| 9.8-3 | `test_iterm_view.py` stale-client and window-open tests; `test_macos_iterm_api.py:145-191` | Covered at unit level; the live UAT cannot reach scenario 3 (finding 3). |
| 9.8-4 | `test_iterm_view.py` CF613 test; `test_macos_iterm_api.py:36-142`; `test_cli_app.py:838-935` | Covered for refusal, timeout, missing tool; default folder and write failure unpinned (findings 1, 5). |

Note: the spec's Story paragraph says the 5 s cadence "was not pinned by its own test (D10)". That is
false: `test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits` exists
at baseline and asserts every gap is 2–5 s. AC-1 is pre-existing coverage, not work of this Story.

## Findings

### The script file's default folder is not under test

- **Severity:** medium
- **Changed surface:** `runtime/celestia/shared/api/impl/macos_iterm_api.py:52` —
  `self._script_folder = script_folder or Path.home() / ".celestia"`.
- **Impacted consumer or site:** `open` and `start` build `MacosItermApi()` with no folder at
  `runtime/celestia/apps/cli_app.py:529`; the tell block is written by `_write_script`
  (`macos_iterm_api.py:102-113`) on every `open_window` (`:59`) and `window_open` (`:66`).
- **Existing test evidence:** every new script test passes `script_folder=tmp_path`
  (`test_macos_iterm_api.py:46,66,81,94,119,136,149,163,175,187`). The only `MacosItermApi(` calls with no
  folder are the `tmux_settings`/version tests (`test_macos_iterm_api.py:216-372`) and the CLI missing-app
  tests (`test_cli_app.py:880,899`), which never reach `osascript`. No test runs `open_window()` or
  `window_open()` with the default folder.
- **Missing verification:** an assertion on where the script lands when no folder is passed.
- **Demonstration:** change line 52 to pass `None` to `mkstemp`; the file goes to `/tmp`. All 168 tests
  still pass because each script assertion injects `tmp_path`. D11's "the file lives under the User's
  Factory data, not `/tmp`" ships unenforced.
- **Consequence:** a tell block that names the attach command is written to the shared temp directory,
  and the only test suite stays green.
- **Disposition:** `patch` — `test_should_write_the_script_under_the_factory_data_when_no_folder_is_passed`:
  monkeypatch `Path.home` to `tmp_path`, call `MacosItermApi(app, run).open_window(ATTACH)`, assert
  `Path(mock_run.argvs[0][1]).parent == tmp_path / ".celestia"`.

### The stopped-versus-CF601 decision is untested when launchd cannot answer

- **Severity:** medium
- **Changed surface:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:78-79` new
  `is_loaded`, exposing the rule at `:71-77` — `except FactoryError: return True`; and
  `runtime/celestia/shared/transports/cli/runner_commands.py:285-288` — `except FactoryError: return response`.
- **Impacted consumer or site:** `celestia status`, wired at `cli_app.py:214-215`.
- **Existing test evidence:** the three new status tests use `FakeLaunchd` only
  (`test_runner_commands.py:523,542,556`); `test_cli_app.py:380` uses `NoJob`. No test calls
  `MacosLaunchdApi.is_loaded`; `_loaded` is exercised only through `write_plist`
  (`test_macos_launchd_api.py:297,310`) and never with `launchctl` raising. `grep OSError` in that file
  finds only the `Popen` case at `:157`.
- **Missing verification:** `is_loaded` True on a zero exit, False on a nonzero exit, True when the call
  raises `FactoryError`; and `status` keeps CF601 when `is_loaded` raises.
- **Demonstration:** change line 77 to `return False` (or delete the `except FactoryError` in `status`);
  every test in the touched files still passes. A starting or wedged Factory whose `launchctl` cannot
  answer then reports `Stopped. No Agent runs.` with exit 0, or a label `CF101` reason replaces the CF601
  the docstring promises.
- **Consequence:** AC-2's "stopped, not a refusal" flips into a false "stopped" that no test observes.
- **Disposition:** `patch` — in `test_macos_launchd_api.py` add a three-case `is_loaded` test
  (`FakeRun(0)`, `FakeRun(1)`, `FakeRun` raising `OSError`); in `test_runner_commands.py` add a
  `FakeLaunchd` whose `is_loaded` raises `FactoryError` and assert the result stays CF601.

### UAT scenarios 3 and 4 cannot run after scenario 1 stops the Factory

- **Severity:** medium
- **Changed surface:** `tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md:114` —
  `**Given** a running Factory with a tmux control client left behind and iTerm2 quit`.
- **Impacted consumer or site:** the case's own sequence. Scenario 1 runs `celestia stop` (lines 63-73);
  the stop boots the job out (line 90) and `advance_stop_usecase.py:249` calls
  `self._tmux.end_session()`, which closes the `factory` session. Scenario 3's first
  `celestia open` (line 117) and scenario 4's `celestia open --json` (line 155 area) both need that
  session.
- **Existing test evidence:** this is the only case that would observe the real System Events probe and
  the real TCC refusal. It is `NOT RUN`; every unit test fakes iTerm2 and launchd.
- **Missing verification:** a `"$CELESTIA" start` (with a wait for the session) at the top of scenario 3's
  Given, and again before scenario 4 when the open path needs the session.
- **Demonstration:** run the case as written. Scenario 3's `open` waits 10 s and answers
  `Open the Factory view with: … (the tmux session factory is not running).`; the `stale-client-present`
  check fails too because the first `open` could not open a window. Scenario 4 then answers the
  session-missing branch (CF000, exit 0), not CF613.
- **Consequence:** the case reports FAIL for correct behaviour, and AC-3's live probe and AC-4's refusal
  stay unproven.
- **Disposition:** `patch` the case, no code change.

### UAT scenario 1's line-count check passes at any cadence

- **Severity:** low
- **Changed surface:** `TC-9.8-01-…md:63-73` — the `while` loop writes one line per second from
  `tail -1 "$RUN_DIR/evidence/tc-9801-s1-stop.err"`; the Then at `:76-77` says "the count of lines is at
  least the wait in seconds divided by 5".
- **Impacted consumer or site:** the only end-to-end check of AC-1's 5 s cadence; the unit tests at
  `test_runner_commands.py:613,649,680` use an injected clock.
- **Existing test evidence:** the unit tests pin gaps, but nothing real runs the loop.
- **Missing verification:** a record of when each *distinct* stderr line appeared.
- **Demonstration:** a product that prints once every 12 s still fills `lines.txt` at one line per second,
  because the loop copies the last line; the stated count check passes. Only the human "gaps between
  changed lines" reading can fail it, and the file keeps no timestamp of the change.
- **Consequence:** a broken cadence passes the automated half of the only live cadence check.
- **Disposition:** `patch` the case's shell — emit a line only when the stderr text changes, with
  `date +%s`, then assert consecutive gaps are at most 5 s.

### `_write_script`'s failure branch is not pinned to CF613

- **Severity:** low
- **Changed surface:** `macos_iterm_api.py:104-112` — the two `except OSError: raise
  FactoryError(ErrorCode.VIEW_FAILED, DID_NOT_RUN)` branches.
- **Impacted consumer or site:** `open_view`'s `except FactoryError` at `iterm_view.py:84-90`, which turns
  CF613 into the one-sentence failed answer.
- **Existing test evidence:** the failure tests cover refusal, timeout and a missing `osascript`
  (`test_macos_iterm_api.py:117-130`), none covers an unwritable script folder.
- **Missing verification:** a test where `mkdir`/`mkstemp`/write raises `OSError`.
- **Demonstration:** delete the `except OSError` at lines 105-107 and 110-112; `open` raises `OSError`,
  `main`'s catch-all (`cli_app.py:577`) answers CF999 instead of the CF613 sentence AC-4 asks for. No
  test fails.
- **Consequence:** an unwritable `~/.celestia` turns the promised one-sentence CF613 into a generic CF999.
- **Disposition:** `patch` — `script_folder` pointing at a regular file; assert `FactoryError` with
  `VIEW_FAILED` and `"osascript did not run"`.

## Other findings

- **Design conflict, medium.** `designs/03-ingress-api/user-control.md:26` still says "when macOS refuses
  the automation, the CLI prints the attach command instead and still exits 0" and "opens nothing when a
  view is already attached". The code, `macos-host.md`'s Failure row and `error-codes.py`'s CF613
  (`Status.FAILED`) now answer exit 1 on the probe of an iTerm2 window. The spec claims "No design edit";
  this line is stale and needs `bmad-correct-course`.
- **Dead code, low.** `view_attached` (`tmux_api.py:40`, `tmux_cli_api.py:225`) has no production caller
  after `iterm_view.py:78` switched to `window_open`; only its three tests and `FakeTmux` keep it alive.
  The build report records this as deviation 3.
- **Vacuous assertion, low.** `test_macos_iterm_api.py:129` — `assert "tell application" not in cause`
  checks the parametrize literal, not the product's message. The equality on line 128 is the real check;
  line 129 reads as a guarantee it does not make.
- **Claim versus evidence, low.** The spec says "`celestia status` still works outside a checkout". With
  `FACTORY_HOME` unset, `test_cli_app.py:603` expects CF101 exit 2; with it set and a stopped Factory,
  `status` calls `label()` and `repo()` raises, so `except FactoryError` returns CF601. Only a live answer
  skips the label and keeps working outside a checkout.
