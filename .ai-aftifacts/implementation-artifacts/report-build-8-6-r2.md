# Build report — Story 8.6, fix round 1 (R1–R8)

Branch `feat/8-6-one-window-two-tabs`, base `ad65b78`, previous head `cde9232`, **new SHA `d0b14ef`**.
Source: `triage-8-6-r1.md`. Commit: `fix(view): read the tab settings before deciding the view exists`.
No design edit, no config key, no error code; the VM was not touched.

## Per id

| id | What changed |
| --- | --- |
| R1 | `macos_iterm_api.py:85` — the parse of `defaults export` now has one guard, `except Exception`, so a cut-off XML body (`ExpatError`), a bad integer (`ValueError`), a bad date (`AttributeError`) and a non-plist (`InvalidFileException`) all answer "no settings" instead of raising. `iterm_view.py:82-86` — `_tmux_tabs_settings` wraps the read, so `open_view` opens the view even if a future read raises; the unknown pair gives the not-set advice. Tests: `test_should_answer_no_settings_when_the_export_is_malformed` (2 cases: truncated XML, bad integer; the existing "not a plist" test is the third fault class) and `test_should_still_open_the_view_when_the_settings_read_raises` |
| R2 | `iterm_view.py:57-62` — the settings are read before the attached check; `_after` (`:73-79`) appends `TABS_NOT_SET` / `TABS_UNSUPPORTED` to `ALREADY_ATTACHED` when the state is not `READY`, and returns the bare sentence when it is. `test_should_say_the_view_is_already_there_when_a_view_is_attached` now expects one read and the advice; `test_should_say_only_the_view_is_already_there_when_the_pair_is_set` pins the ready case |
| R3 | `iterm_view.py:60` — `tmux.open_placeholder(LABS_TAB, …)` runs before the attached check, so a view attached by hand gets the Labs tab. The attached tests assert the placeholder |
| R4 | `macos_iterm_api.py:59,113-121` — `_mode` accepts `2` and `"2"`; `1` is still `1`, any other text and a boolean are `None`. `test_should_read_the_tmux_window_mode_in_either_spelling` (5 cases) |
| R5 | `tmux_cli_api.py:22,137-144` — `view_attached` asks `list-clients -t factory -F '#{client_control_mode}'` and counts a row only when it is exactly `1`, so a client of another session, a normal terminal client, and a malformed row are not the view. New tests in `test_tmux_cli_api.py:366,381,393` (attached, empty, non-control), the first also pinning the exact argv |
| R6 | `iterm_view.py:23-37` — the advice no longer ends with `Then run: tmux -L celestia -CC attach -d -t factory`. Both sentences end with `Quit iTerm2 and open it again, then run: celestia open.` The failed-open sentence keeps the attach command (P6). `TC-8.6-02`, `TC-8.6-04` and their plan rows updated to grep the new tail and to assert the `-d` command is absent |
| R7 | `test_iterm_view.py:166` — `test_should_print_the_reason_and_no_advice_when_an_old_iterm2_cannot_open`: `NO_SETTING` plus a reason gives the attach-command sentence with the reason and no advice |
| R8 | `iterm_view.py:31-36` — "Update iTerm2 to 3.6 or later", the floor the rule enforces. `iterm_tmux_settings.py` docstring now says the rule answers the not-set advice for an unknown value, which is what it does |

Two UAT case edits follow from R6 and from the case's own Given: `TC-8.6-02` checks the new tail and the
absent `-d` command; `TC-8.6-04` checks `3.6` and the same; `TC-8.6-03` now makes its own view with the
pair on, so its exact `ALREADY_ATTACHED` check holds and the case runs alone.

## Mutation per pin

Source mutated, one named test run, file restored.

| Pin | Mutation | Result |
| --- | --- | --- |
| R1 total read | `except Exception` → `except plistlib.InvalidFileException` | KILLED (`test_should_answer_no_settings_when_the_export_is_malformed`) |
| R1 view survives a raising read | `_tmux_tabs_settings` → a bare `return iterm.tmux_settings()` | KILLED (`test_should_still_open_the_view_when_the_settings_read_raises`) |
| R2 read before the decision | the attached early return put back ahead of the read, returning bare `ALREADY_ATTACHED` | KILLED (`test_should_say_the_view_is_already_there_when_a_view_is_attached`) |
| R3 placeholder first | the placeholder moved after the attached check | KILLED (same test, the placeholder assert) |
| R4 string `"2"` | `if value == "2": return 2` disabled | KILLED (`…[string-2]`) |
| R5 control mode only | `line.strip() == "1"` → any non-empty row | KILLED (`test_should_answer_no_view_when_the_client_is_not_a_control_client`) |
| R5 session scope | `-t factory` dropped from `list-clients` | KILLED (`test_should_answer_the_view_is_attached_when_a_control_client_watches_the_factory_session`) |
| R6 no attach command | the `TABS_NOT_SET` tail → `Then run: {ATTACH_COMMAND}.` | KILLED (`test_should_print_both_setting_paths_when_the_pair_is_not_set`, and the `test_cli_app.py` criterion-2 test) |
| R7 reason survives | the reason branch returns `_after(...)` instead of the attach sentence | KILLED (`test_should_print_the_reason_and_no_advice_when_an_old_iterm2_cannot_open`) |
| R8 3.6 | `3.6 or later` → `3.7 or later` | KILLED (`test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting`) |

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1136 files already formatted`, exit 0 |
| `ruff check` | `All checks passed!`, exit 0 |
| `pytest` | `5969 passed in 351.45s`, exit 0 (5,956 before; +13: 2 malformed-export cases, 5 mode spellings, 3 `view_attached` tests, 3 in `test_iterm_view.py`) |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0`, exit 0 |

## Not fixed, with the reason

- **iTerm2 below 3.6 whose pair was written by hand answers `READY`** (blind-hunter F9): the rule checks
  the pair before the version. Triage did not list it; a version-first order would change `P4`'s state
  table, so it needs a decision, not a silent edit.
- **The two reads can add up to 120 s before the window** (blind-hunter L2): R2 requires the read before
  the attached decision, and both reads reuse `OSASCRIPT_TIMEOUT`. A shorter read timeout would change
  the tuned number the design records; noted for the epic sweep.
- **`defaults export` is decoded as UTF-8 text before `plistlib`** (blind-hunter L3): real `defaults
  export` answers an XML plist; a binary answer now fails safely into "no settings" (R1), so the User gets
  advice instead of a crash. Capturing bytes changes `Run`'s type for every fake; left as it is.
- **No structural test forbids `subprocess` in `shared/transports/`**: pre-existing layer-guard gap,
  accepted by the triage for the epic-close sweep.
