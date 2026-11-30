# Verification Gap Review — Story 8.6, round 2

Lens: `verification-gap-finder`. Target: `git diff ad65b78..d0b14ef` on `feat/8-6-one-window-two-tabs`.
Mutation worktree: `/tmp/verify-gap-8-6-r2/repo` at `d0b14ef`, clean after every mutation.
Driver: `/tmp/verify-gap-8-6-r2/mutate.py` and `mutate_extra.py`.

Baseline in the worktree: the five test files that touch the changed symbols (`test_iterm_view.py`,
`test_macos_iterm_api.py`, `test_tmux_cli_api.py`, `test_tmux_tabs.py`, `test_cli_app.py`) hold 163 tests
and all pass. A repo-wide grep for `tmux_tabs_state`, `tmux_settings`, `ItermTmuxSettings` and
`MacosItermApi` finds no other test file, so a mutation that survives those five survives the suite.
Each mutation was applied alone, the five files were run, and the file was restored.

## R1–R7 are pinned

| id | Behaviour removed | Red test |
| --- | --- | --- |
| R1a | `except Exception` on the `plistlib` parse → `except plistlib.InvalidFileException` | `test_macos_iterm_api.py:189::test_should_answer_no_settings_when_the_export_is_malformed[truncated-xml]` and `[bad-integer]` |
| R1b | `_tmux_tabs_settings` → a bare `return iterm.tmux_settings()` | `test_iterm_view.py:199::test_should_still_open_the_view_when_the_settings_read_raises` |
| R2 | the attached check returns bare `ALREADY_ATTACHED`, after the read | `test_iterm_view.py:87::test_should_say_the_view_is_already_there_when_a_view_is_attached` |
| R3 | `open_placeholder` moved after the attached check | the same test, at its `placeholders == [("Labs", …)]` assertion (`test_iterm_view.py:104`) |
| R4 | `if value == "2": return 2` disabled | `test_macos_iterm_api.py:208::test_should_read_the_tmux_window_mode_in_either_spelling[string-2]` |
| R5a | `line.strip() == "1"` → any non-empty row | `test_tmux_cli_api.py:393::test_should_answer_no_view_when_the_client_is_not_a_control_client` (also `test_cli_app.py:649`) |
| R5b | `-t factory` dropped from `list-clients` | `test_tmux_cli_api.py:366::test_should_answer_the_view_is_attached_when_a_control_client_watches_the_factory_session` |
| R6 | the `TABS_NOT_SET` tail → `Then run: {ATTACH_COMMAND}.` | `test_iterm_view.py:123::test_should_print_both_setting_paths_when_the_pair_is_not_set` (also `test_cli_app.py:649`) |
| R7 | the reason branch → `_after(…)`, so the advice overwrites the reason | `test_iterm_view.py:166::test_should_print_the_reason_and_no_advice_when_an_old_iterm2_cannot_open` (also three `test_cli_app.py` tests) |

All nine mutants were killed. No R1–R7 behaviour survives its mutation.

The R1a mutant is masked at the `open_view` boundary by R1b's wrapper: the view still opens, but the
version is lost, so an old iTerm2 gets `TABS_NOT_SET` instead of `TABS_UNSUPPORTED`. The API test is the
only pin on the parse guard.

## Criterion answers

| # | Pinned by | Can it pass while the product does the wrong thing? |
| --- | --- | --- |
| 1 | `test_iterm_view.py:69` pins `READY` → `OPENED`, one `[ATTACH]` call, the `Labs` placeholder and one read; tab names outside it (`new-session … -n Factory`, literal `Labs`). The window layout itself is observed only by UAT `TC-8.6-01`, which is **NOT RUN**. | In the unit suite, yes: no test can see iTerm2's layout. In the case, the counts (`windows == 1`, `tabs of window 1 == 2`) can fail, but the tab *titles* rest on the screenshot. Not a fixable unit gap; the case is the check. |
| 2 | `test_iterm_view.py:123`, `test_cli_app.py:649`, `test_iterm_view.py:199` | Yes, in one place only: the UAT case's "still opens" check cannot fail. See Gap 1. |
| 3 | `test_iterm_view.py:87` (sentence, `commands == []`, `settings_reads == 1`, placeholder) and `test_iterm_view.py:109`; `test_tmux_cli_api.py:366,381,393` | No. The attached check is pinned from both sides; R2 and R3 mutants are red, and a non-control or other-session client is pinned as "not attached". |
| 4 | `test_iterm_view.py:146`, `test_macos_iterm_api.py:189`, `test_tmux_tabs.py:90` | Yes, twice. Gap 1 (the case's "still opens") and Gap 2 (a hand-set pair below 3.6 answers `READY`, so the manual step is never named). Gap 3 gives the wrong advice for one fault. |

The three cases named in the brief:

- **Attached plus pair off.** No. `test_should_say_the_view_is_already_there_when_a_view_is_attached`
  (`test_iterm_view.py:87`) passes `PAIR_OFF`, asserts the exact sentence
  `f"{ALREADY_ATTACHED} {TABS_NOT_SET}"`, `commands == []`, one settings read and the `Labs`
  placeholder. R2 and R3 mutants are red there.
- **Criterion 2's "still opens" when the settings read raises.** No.
  `test_should_still_open_the_view_when_the_settings_read_raises` (`test_iterm_view.py:199`) makes the
  fake raise and asserts `[ATTACH]` was sent and the not-set advice was printed; R1b is red without the
  wrapper. `_tmux_tabs_settings` (`iterm_view.py:84-87`) catches every exception, so a future read fault
  degrades to advice, not to `CF999`.
- **Criterion 4 "never fails" through the CLI.** The sentence path returns to `Response.ok`, and the
  pair-off CLI test (`test_cli_app.py:649`) pins exit 0 for the same `Response.ok` shape. No gap.

## Findings

### The UAT "view did open anyway" checks cannot fail

- **Changed surface:** the criterion-2 and criterion-4 cases verify "still opens" with
  `cat …-windows.txt` prints at least `1` (`tests/uat/testcases/TC-8.6-02-setting-path-when-the-pair-is-off.md:84-85`,
  `tests/uat/testcases/TC-8.6-04-iterm2-without-the-setting.md:91-92`).
- **Impacted consumer or site:** the only observation that the real window opened for criteria 2 and 4;
  both cases start iTerm2 with `open -a iTerm`, which already leaves one window, and both already write
  `…-clients-before.txt` = `0` (lines 45 and 67) yet never read the client list again.
- **Existing test evidence:** `test_iterm_view.py:123` and `:146` pin that `open_window(ATTACH)` is called;
  they cannot observe a window. The case is the real observation and it is satisfied before `celestia open`
  runs.
- **Missing verification:** a post-open read of `list-clients -F '#{client_control_mode}'` that must print
  one `1`. D26 says a view with the pair off "may show more than one window or an extra tab", so a window
  count is not a safe substitute; the control client is what `open_window` alone creates.
- **Demonstration:** make `open_view` return the pair-off sentence without calling `open_window`; the unit
  tests go red, but `TC-8.6-02` would still pass because `open -a iTerm` already answered `1` window and
  the case never re-reads the client list. `TC-8.6-04` has the same shape.
- **Consequence:** criterion 2 and criterion 4 can be recorded PASS while no view opened.
- **Disposition:** `patch` — add `tmux -L celestia list-clients -F '#{client_control_mode}' > …-clients-after.txt`
  after the open and require one line `1`, in both cases. `TC-8.6-01` needs no edit: its `tabs of window 1 == 2`
  fails when nothing opens.

### The P4 order (pair before version) is not pinned

- **Changed surface:** `tmux_tabs_state` tests the pair before the version
  (`runtime/celestia/shared/domain/rules/tmux_tabs.py:30-35`), so a hand-set pair answers `READY` even on an
  iTerm2 below 3.6. P4 and `report-build-8-6-r2.md` (deviation 1) make that the intended order.
- **Impacted consumer or site:** `open_view` (`iterm_view.py:58,66-70`): `READY` returns the bare `OPENED`
  sentence, so criterion 4's manual step is not printed.
- **Existing test evidence:** `test_tmux_tabs.py:44` uses only `3.7.3`; every `3.5.10`/`3.0.2`/`2.9` case
  (`:90`) has the pair off. No test runs the overlap.
- **Missing verification:** one case `ItermTmuxSettings(version="3.5.10", open_tmux_windows_in=2,
  auto_hide_client_session=True)` → `READY`.
- **Demonstration:** move the version test above the pair test in `tmux_tabs_state` (a natural reading of
  the state table). All five files stay green: 163 passed. The hand-set `3.5.10` User then gets
  `TABS_UNSUPPORTED` instead of `OPENED`.
- **Consequence:** a silent reorder changes the advice for the overlap, and the suite cannot tell which
  order the Story decided.
- **Disposition:** `patch` — parametrize `test_should_answer_ready_when_the_pair_is_set`
  (`test_tmux_tabs.py:44`) over `3.7.3` and `3.5.10`.

### The `OSError` half of the two read guards is unpinned

- **Changed surface:** `_preferences` and `_version` catch `subprocess.TimeoutExpired, OSError`
  (`runtime/celestia/shared/api/impl/macos_iterm_api.py:79`, `:106`).
- **Impacted consumer or site:** `open_view` (`iterm_view.py:57`) and the advice it prints for an old
  iTerm2; `_tmux_tabs_settings` masks a raised fault, so the view still opens.
- **Existing test evidence:** the only raising rows in `test_macos_iterm_api.py` are for `open_window`
  (`:91-92`). No test makes `defaults export` or `plutil` raise. Searching every `MacosItermApi` test
  (`test_macos_iterm_api.py`, `test_cli_app.py`) finds none.
- **Missing verification:** two rows that raise `subprocess.TimeoutExpired` and `FileNotFoundError` from
  `defaults export` and from `plutil`, asserting the settings object.
- **Demonstration:** remove `OSError` from either except. 163 pass. If `_preferences` raises, the version is
  never read, so a `3.5.10` app gets `TABS_NOT_SET` (row-setting advice) instead of `TABS_UNSUPPORTED`
  (update step).
- **Consequence:** criterion 4 can pass — view opens, a manual step is named, nothing fails — while the
  named step is the wrong one.
- **Disposition:** `patch` — add the two raising rows in the shape of
  `test_should_answer_the_reason_when_osascript_fails`.

## Other findings

- Criterion 1 has no executed proof: `TC-8.6-01` is `NOT RUN` (`tests/uat/test-plan.md:519`), and the unit
  suite cannot observe one window with two tabs. That is the leader's phase, not a code gap.
- `open_view`'s docstring says the settings are read "on every path" (`iterm_view.py:51`); the
  missing-session path returns before the read (`:54-56`). Doc wording only.

## State

- Worktree `/tmp/verify-gap-8-6-r2/repo` is clean at `d0b14ef`; every mutation was restored by the driver.
- No product edit, no commit, no VM, nothing left running.
- Counts: 9 mutants, 9 killed. 3 gaps; one of them sits in two of the Story's UAT cases.
