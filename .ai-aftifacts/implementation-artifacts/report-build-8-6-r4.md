# Build report — Story 8.6, tab-name fix after UAT run 2026-11-30-04

Branch `feat/8-6-one-window-two-tabs`, previous head `5302267`, **new SHA `1da4c7c`**.
Source: UAT run `tests/uat/run/2026-11-30-04/summary.md`, `## Tab label diagnosis`. No UAT case touched,
no `AGENTS.md`, no design folder, no config key, no VM run.

## The cause, from the diagnosis

- A `-CC` tab is titled from tmux `set-titles-string` **only when `set-titles` is on**; with it off the tab
  keeps iTerm2's own session name for the attaching shell, so `tmux list-windows` reads `Factory`/`Labs`
  while both tabs read `↣ admin@Manageds-Virtual-Machine:~` (summary table, `exp-A1`/`exp-A2`).
- `automatic-rename off` + `allow-rename off` changed nothing (`exp-A2`); pane and OSC `0` titles do not
  reach the tab (`exp-D`/`exp-E`/`exp-F`).
- `set-titles on` with `set-titles-string '#{window_name}'` makes the tabs read `↣ Factory` and `↣ Labs`
  (`exp-I`), and no iTerm2 preference governs this path (`exp-A1-prefs-title-tab.txt`, `exp-G`).
- The Factory owns `tmux -L celestia`, so the two options on that server are the whole fix.

## What changed

| File | Change |
| --- | --- |
| `shared/domain/apis/tmux_api.py` | `name_tabs_after_windows()`: the protocol method, documented as "a refusal is ignored: a tab title must never cost the view" |
| `shared/api/impl/tmux_cli_api.py` | `name_tabs_after_windows` runs `set-option -g set-titles on` and `set-option -g set-titles-string '#{window_name}'` through `_tmux`, the unchecked call the file already uses for `automatic-rename`, so a refusal is silent |
| `transports/cli/iterm_view.py` | `_name_tabs(tmux)` calls it and swallows `OSError` / `FactoryError`; `open_view` calls it after the settings read and before the attached check, so both paths that reach iTerm2 relabel, and the session-missing path does not |
| `apps/test_cli_app.py` | `_NoRealView` gains the method, so a test that reaches the real tmux still fails loudly |

## Tests, one per requirement

| Requirement | Test |
| --- | --- |
| Called once on the open path | `test_iterm_view.py` `test_should_open_one_window_when_the_two_tab_settings_are_set` (`named == 1`) |
| Called on the attached path too | `test_should_say_the_view_is_already_there_when_a_view_is_attached` (`named == 1`) |
| Skipped where iTerm2 is never reached | `test_should_print_attach_command_without_iterm2_when_the_session_never_comes_up` (`named == 0`) |
| The CLI call names both options | `test_tmux_cli_api.py` `test_should_set_both_tab_title_options_on_the_private_server` (exact argv, both lines) |
| A refused `set-option` raises nothing | `test_should_answer_nothing_when_tmux_refuses_a_tab_title_option` (rc 1 on both calls) |
| A refusing tmux never fails `open_view` | `test_iterm_view.py` `test_should_open_the_view_when_the_tab_title_option_is_refused` (`OPENED`, the window still opens) |

## Mutation per pin

Source mutated, one named test run, file restored.

| Pin | Mutation | Result |
| --- | --- | --- |
| The call happens | `_name_tabs(tmux)` removed from `open_view` | KILLED (`test_should_open_one_window_when_the_two_tab_settings_are_set`) |
| Only paths that reach iTerm2 | the call moved above the session-missing return | KILLED (`test_should_print_attach_command_without_iterm2_when_the_session_never_comes_up`) |
| Both options | the `set-titles-string` call deleted | KILLED (`test_should_set_both_tab_title_options_on_the_private_server`) |
| A refusal is silent | `_tmux` → `_checked` on `set-titles` | KILLED (`test_should_answer_nothing_when_tmux_refuses_a_tab_title_option`) |
| A refusing tmux never fails the view | the guard in `_name_tabs` removed | KILLED (`test_should_open_the_view_when_the_tab_title_option_is_refused`) |

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1136 files already formatted`, exit 0 |
| `ruff check` | `All checks passed!`, exit 0 |
| `pytest` | `5982 passed in 357.66s`, exit 0 (5,979 before; +3: the refusal test, the two CLI option tests) |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0`, exit 0 |

## Not verified here

The live tab labels: no VM run was allowed in this phase. `TC-8.6-01`'s tab-title assertion is the proof,
and the diagnosis already measured the option pair on the guest (`exp-I`). The sentence `OPENED` is
unchanged, so no other case text moves.
