# Build report — Story 8.6, fix round 2 (S1–S5)

Branch `feat/8-6-one-window-two-tabs`, base `ad65b78`, previous head `d0b14ef`, **new SHA `e83f34d`**.
Source: `triage-8-6-r2.md`. UAT cases untouched: T1 and T2 belong to the verifier. No design edit, no
config key, no error code, no VM run.

## Per id

| id | What changed |
| --- | --- |
| S1 | `iterm_view.py:58-63` — the settings are read first, then `view_attached()` answers `ALREADY_ATTACHED` (plus advice), and only the path below it writes `open_placeholder`. An attached view now touches neither tmux nor iTerm2, so "nothing new was opened" is true. The R3 test is inverted: both attached tests assert `placeholders == []` |
| S2 | `iterm_view.py:88-93` — `_tmux_tabs_settings` catches `OSError`, `subprocess.TimeoutExpired` and `FactoryError` only. `test_should_still_open_the_view_when_the_settings_read_raises` is parametrized over those three, and the new `test_should_raise_a_programming_error_from_the_settings_read` pins that a `RuntimeError` escapes and no window is opened |
| S3 | `macos_iterm_api.py:113-131` — `_mode` parses the value as a number: `2`, `2.0`, `"2"` and `" 2"` all answer `2`; a fraction (`2.5`, `"2.5"`), a non-numeric text and a boolean stay absent. The mode table grew from five to ten cases |
| S4 | Tests only: `test_should_answer_no_settings_when_defaults_cannot_run` and `test_should_answer_no_version_when_plutil_cannot_run` raise `OSError` from each read, so the `OSError` half of both guards is pinned |
| S5 | Test only: `test_should_answer_ready_when_an_old_iterm2_has_the_pair_set` pins the rule's pair-before-version order. The triage's example (old iTerm2, pair off, `NO_SETTING`) already exists and cannot fail under a version-first reordering, so the pair-on input is the one that pins the order |

## Mutation per pin

Source mutated, one named test run, file restored. A stale `__pycache__` from the reordered-rule mutation
made the first full run fail once; every cache under `runtime/` and `tests/` was removed and the four gates
re-run from clean bytecode (numbers below are the clean run).

| Pin | Mutation | Result |
| --- | --- | --- |
| S1 attached view untouched | `open_placeholder` moved back above the attached check | KILLED (`test_should_say_the_view_is_already_there_when_a_view_is_attached`) |
| S2 no blanket guard | the catch → `except Exception` | KILLED (`test_should_raise_a_programming_error_from_the_settings_read`) |
| S2 fault list | the catch → `except OSError` | KILLED (`test_should_still_open_the_view_when_the_settings_read_raises`, 2 of 3 cases) |
| S3 string spelling | the `str` branch removed from `_mode` | KILLED (`…[padded-2]`) |
| S3 float spelling | the `float` branch removed from `_mode` | KILLED (`…[float-2]`) |
| S4 defaults `OSError` | `OSError` dropped from the `_preferences` guard | KILLED (`test_should_answer_no_settings_when_defaults_cannot_run`) |
| S4 plutil `OSError` | `OSError` dropped from the `_version` guard | KILLED (`test_should_answer_no_version_when_plutil_cannot_run`) |
| S5 pair-before-version | the rule reordered version first | KILLED (`test_should_answer_ready_when_an_old_iterm2_has_the_pair_set`) |

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1136 files already formatted`, exit 0 |
| `ruff check` | `All checks passed!`, exit 0 |
| `pytest` | `5980 passed in 363.72s`, exit 0 (5,969 before; +11: 2 more fault classes, the programming-error test, 5 more mode cases, 2 `OSError` tests, the rule-order test) |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0`, exit 0 |

## Notes for the leader

- `tests/uat/testcases/TC-8.6-03-a-second-open-opens-nothing.md` holds an uncommitted one-line edit in the
  working tree that is not mine (a line join in the first **Then**); it is left unstaged for the verifier.
- The rule's pair-before-version order is now pinned as behaviour. Blind-hunter F9 read that order as a
  defect; round 2's triage did not list it, so the order stands and the test says so.

## Follow-up (SHA `5302267`)

`_tmux_tabs_settings` caught `subprocess.TimeoutExpired`, which no `ItermApi` implementation can raise at
that boundary: `MacosItermApi._preferences` (`macos_iterm_api.py:79`) and `_version` (`:106`) catch
`TimeoutExpired` and `OSError` themselves, so the branch was dead and it forced `import subprocess` into
`shared/transports/`. The catch is now `except OSError, FactoryError`, the `subprocess` import is gone from
both the module and its test, the docstring names the two faults and says a timeout never reaches the
transport, and the `timeout` row of the parametrized test is deleted. The `os-error` and `factory-error`
rows still pass (advice printed, view opened), and the programming-error test still lets a `RuntimeError`
escape. Mutation: drop `OSError` from the catch → the `[os-error]` case KILLED the mutant. Gates after the
change, on clean bytecode: `ruff format --check` `1136 files already formatted`; `ruff check` `All checks
passed!`; `pytest` `5979 passed in 354.27s` (5,980 before, one timeout row removed); `node --test`
`36 pass, 0 fail`.
