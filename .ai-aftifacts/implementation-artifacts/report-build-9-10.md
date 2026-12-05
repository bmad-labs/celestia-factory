# Build report — Story 9.10: Agents address each other correctly

Branch `feat/9-10-pronouns`, from `main` at `c787d40c`.

## Delivered

- Term Set entries in both shipped sets are `{name, pronouns}` objects; the prompts ask for pronouns.
- `name_of` stays the one name normaliser; `pronouns_of`, `TermSet.pronouns`, `user_pronouns` and
  `lab_pronouns` read the pronoun, `they/them` when absent. A non-string `pronouns` is `CF608` at load.
- `lab-create` accepts `{name, pronouns}` for `dev`/`validator`; `lab.created` records
  `dev_pronouns`/`validator_pronouns` (`they/them` for a bare name).
- All seven Role skills read names and pronouns at boot and address as `Name (pronouns)`; the User uses
  only the User entry, else `they/them`.

## Tests

First failing test, red before the fix:
`shared/config/test_load_config.py::test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load`.

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1151 files already formatted |
| `ruff check` | All checks passed! |
| `pytest` | 6701 passed, 0 failed |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

## UAT

`tests/uat/testcases/TC-9.10-01-agents-address-each-other-correctly.md`, `NOT RUN` (drivable,
unscheduled). Scenarios 1-2 need no court; scenario 3, the Agent's own words, is BLOCKED until a court
runs. No VM and no `tests/uat/run/` folder was touched.

## Notes

- `request.submitted` keeps `{lab, dev, validator}` as strings because `P_REQUEST_SUBMITTED` holds that
  shape; the pronouns live on `lab.created`.
- Clause 31's design change was already on `main`; no design file was edited.
- The pre-existing dirty `tests/uat/run/2026-11-10-01/product*` entries were left unstaged.
