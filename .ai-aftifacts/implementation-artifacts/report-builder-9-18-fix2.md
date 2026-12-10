# Builder report — Story 9.18, verifier fix 2

Branch `feat/epic-9-reliability`, base `69a49623`. Verifier findings F1, F3 and F4 on
`report-verify-9-18.md`.

## Findings

| # | Fix | Test |
| --- | --- | --- |
| F1 | `is_own_scratchpad` checks the path relative to the resolved root: `<slug>/<session_id>/scratchpad/<anything>` is the session's, so a nested file is allowed again; another session's folder, the folder itself and a symlink out stay refused | `test_should_allow_a_nested_write_when_it_stays_under_the_sessions_scratchpad`, `test_should_refuse_a_nested_write_when_the_scratchpad_belongs_to_another_session`; the direct-child, other-session, folder, symlink and slug tests stay green |
| F3 | the root-`report/` test loads the python and go preset commands and reads the actual `--ignore` globs, instead of its own constant | `test_should_ignore_only_the_root_report_folder_when_a_preset_ships` (python, go) |
| F4 | the spec's AC 1 falsifier names the preset's 13 globs, not "seven" | spec `:270` |

## Gates

1. `ruff format --check`: `1182 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `7161 passed in 452.24s`.
4. `node --test "installer/**/test_*.mjs"`: `tests 37`, `pass 37`, `fail 0`.

## Mutant (exported copy, red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| Require exactly one part below `scratchpad/` (`len(parts) != 4`) | `test_should_allow_a_nested_write_when_it_stays_under_the_sessions_scratchpad` | red: nested file refused |

## Limits

- Another session's nested file is refused by the `session_id` segment, tested; an Agent with the
  session's id cannot exist, so the allow stays bounded.
- **UAT `TC-9.18-01` and its fixture are untouched and NOT RUN**; the leader runs it on `factory-lab`.
