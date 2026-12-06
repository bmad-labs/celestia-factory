# Verify report — Story 9.10, round 1

Story: 9.10 Agents address each other correctly (`epics.md:2444-2459`; CAP-10 `SPEC.md:135-145`; FR-37;
D20; G1-G3). Branch `feat/9-10-pronouns`, head `860edaaf`, base `main` at `c787d40c`, one commit.
Verifier `verifier-9-10`, independent of the builder.

**Verdict: PASS. Safe to merge.** All four gates match the record (`6701 passed`). Five targeted mutations
turn red, including the four the brief named. AC1-AC3 hold. One medium finding is dead production code
(F1); AC2's prompt half has no pinning test (F2, proven by a sixth mutation that leaves every gate
green). F3 is low.

## Gates

Run from the repo root on `860edaaf`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6701 passed in 401.27s (0:06:41)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The counts match `report-build-9-10.md` (`6701 passed`, 37 installer tests).

## Mutations (own export)

Export: detached worktree at `860edaaf` under the approved temp folder, removed after the checks. Each
mutation was reverted with `git checkout -- runtime` before the next one.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | bare name shipped: `teyvat.toml` `po` reverted to `po = "Nahida"` | **1 failed** | `test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load` (`{'teyvat': ['po']} != {'teyvat': []}`, `test_load_config.py:440`) |
| 2 | Lab without recorded pronouns: `"dev_pronouns": create.pronouns["dev"],` deleted (`execute_request_usecase.py:1639`) | **1 failed** | `test_should_record_both_pronouns_when_a_lab_is_created` (`KeyError: 'dev_pronouns'`, `:2141`) |
| 3 | User pronoun inferred: `user_pronouns` maps the name `Phanes` to `he/him` (`display_names.py:52`) | **2 failed** | `test_should_read_the_users_pronouns_when_the_term_set_names_them`, `test_should_read_they_them_when_the_user_entry_has_no_pronouns` (`they/them != he/him`) |
| 4 | bare-string name crashes: `name = name_of(value)` replaced by `name = value["name"]` (`execute_request_usecase.py:1864`) | **1 failed** | `test_should_record_they_them_when_a_lab_member_has_no_pronouns` (`TypeError: string indices must be integers`, `:1864`) |
| 5 | prompt no longer asks for pronouns: the added sentence removed from both shipped prompts | **93 passed** — no test goes red (F2) | none |

## AC re-check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.10-1 | PASS | Both shipped sets hold 9 entries, 9 with a non-empty `pronouns`; `user` is `they/them` in both (`teyvat.toml:13-21`, `enterprise.toml:10-18`). The shipped-set test names any bare entry (`test_load_config.py:419-441`), and mutation 1 is red. `test_default_config.py:181-182` also asserts every entry's `pronouns` |
| 9.10-2 | PASS (F2) | The prompts ask for each member's name with its pronouns (`teyvat.toml:9-10`, `enterprise.toml:4-6`). `lab-create` reads `{name, pronouns}` or a bare string (`execute_request_usecase.py:1852-1879`) and `lab.created` records `dev_pronouns`/`validator_pronouns` (`:1639-1641`); the schema already allowed both optional fields (`P_LAB_CREATED.schema.json:43-55`). Mutations 2 and 4 are red; `request.submitted` keeps names as strings (`execute_request_request.py:69-73`). The prompt sentence itself has no test (F2) |
| 9.10-3 | PASS | `pronouns_of` falls back to `they/them` for a bare name, an object without `pronouns`, and a blank value (`config.py:123-132`); a non-string value is `CF608` at load (`load_config.py:166-179`, `ErrorCode.CONFIG_INVALID = CF608`, `error_codes.py:215-221`). `user_pronouns` reads only the User entry, else `they/them` (`display_names.py:50-52`); mutation 3 is red. All 7 Role skills carry the `Name (pronouns)` clause and the User fallback (`test_skill_sendmessage_names.py:66-78`) |

Spot checks:

- `name_of` still the one name normaliser for both forms, answering `""` for no string name
  (`config.py:108-121`).
- `CF608` names `names.<id>.pronouns` and refuses a non-string or blank value
  (`load_config.py:173-179`).
- Naming prompt keeps the PRD sentence as its prefix and appends the pronoun request
  (`test_default_config.py:180`).
- Skill boot text: all seven files read names and pronouns at Boot step 4 and read `dev_pronouns`/
  `validator_pronouns` from `lab.created`; `test_skill_sendmessage_names.py:24-47` pins the exact clause.

## UAT and record

- Case: `tests/uat/testcases/TC-9.10-01-agents-address-each-other-correctly.md`, three scenarios.
  Status `NOT RUN` (drivable, unscheduled); scenario 3 `BLOCKED` until a court runs. Label matches
  `tests/uat/test-plan.md:637`. No run folder was added; the dirty `tests/uat/run/2026-11-10-01/product*`
  entries predate this branch.
- Counts: 9 names per shipped set, 9 with pronouns; 7 Role skills with the clause; 4 name/pronoun fields
  in `lab.created`; 6701 unit tests and 37 installer tests.

## Findings

**F1 — medium. Three pronoun readers have no production caller.** `user_pronouns`
(`display_names.py:50-52`), `lab_pronouns` (`:55-68`) and `TermSet.pronouns` (`config.py:147-150`,
used only by `user_pronouns`) are exercised only by tests. No non-test module imports them; the Agent
addressing rule lives entirely in the skill prose. This is Dead Code and Speculative Generality by the
guide: either wire one consumer (for example a presenter that prints `Name (pronouns)`) or delete the
three symbols and keep `pronouns_of`, which is used (`execute_request_usecase.py:1869`). AC3 still holds
through the skill text, so this does not block the merge.

**F2 — low-medium. AC2's prompt half has no pinning test.** Mutation 5 removes the pronoun request from
both shipped prompts and 93 tests in `test_default_config.py`, `test_load_config.py` and
`test_skill_sendmessage_names.py` still pass, because the prompt test only checks the PRD prefix
(`test_default_config.py:180`). Add `assert "pronouns" in target["lab_naming_prompt"]` (or the exact
sentence) to `test_should_match_prd_names_and_extend_the_prompt_when_a_term_set_ships`.

**F3 — low. Misleading docstring.** `display_names.py:51` reads "The User's pronouns come only from the
User's Term Set entry; no entry reads `they/them`." The code returns `they/them` when the entry is
absent; the intended sentence is "an absent entry reads `they/them`." Reword it.

**Safe to merge?** Yes. Gate 3 is `6701 passed`; the four named mutations are red; AC1-AC3 hold. Fix F1
and F2 in a follow-up or the round-1 fix, and reword F3.
