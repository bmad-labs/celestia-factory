---
id: '9.10'
title: 'Agents address each other correctly'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: 'c787d40c'
---

# 9.10 Agents address each other correctly

Source: `epics.md:2444-2459`. Requirements: FR-37. Capability: CAP-10
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:135-145`). Decisions: D20.

As the User,
I want every display name to carry its pronouns,
So that Agents refer to each other and to me correctly (FR-37).

## Story

The Term Set schema already accepted `{name, pronouns}`, but both shipped sets held bare strings, the
loader dropped the pronouns, `lab-create` carried names only, and no skill mentioned pronouns. A Role
skill could therefore read a name and had nothing to address that Agent or the User with.

Now both shipped sets hold an object per name. `name_of` stays the one normaliser for a display name and
`pronouns_of` is the one normaliser for its pronouns; a bare name, or an object without pronouns, reads
`they/them`. A `pronouns` value that is not a string refuses the load as `CF608`. The Lab naming prompt
asks for each member's name with its pronouns, `lab-create` accepts `{name, pronouns}` for `dev` and
`validator`, and `lab.created` records `dev_pronouns`/`validator_pronouns`, `they/them` when the DM sent
a bare name. Every Role skill reads names and pronouns together at boot, addresses a peer as
`Name (pronouns)`, and takes the User's pronouns only from the User's Term Set entry, `they/them` when it
has none.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a shipped Term Set | every name has a `pronouns` value, and a test fails on a name without one | `epics.md:2450-2451` |
| 2 | a Lab is created | the naming prompt returns pronouns for both members, and `lab.created` records them | `epics.md:2452-2453` |
| 3 | the User's Term Set entry has no pronouns | every Agent uses `they/them` for the User and never infers pronouns from a name | `epics.md:2454-2459` |

## AC to test

| AC | Test |
| --- | --- |
| 9.10-1 | `shared/config/test_load_config.py` — `test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load`, `test_should_name_the_entry_without_pronouns_when_a_term_set_holds_a_bare_name`; `runtime/config/test_default_config.py` — `test_should_match_prd_names_and_extend_the_prompt_when_a_term_set_ships`; `shared/domain/entities/test_config.py` — `test_should_read_the_pronouns_when_a_term_set_entry_holds_them` |
| 9.10-2 | `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_record_both_pronouns_when_a_lab_is_created`, `test_should_record_they_them_when_a_lab_member_has_no_pronouns`, `test_should_record_the_names_as_strings_when_a_lab_is_created_with_pronouns`; `shared/domain/rules/test_display_names.py` — `test_should_read_both_pronouns_when_a_lab_is_open`, `test_should_read_they_them_when_a_lab_member_has_no_pronouns`, `test_should_forget_lab_pronouns_when_its_lab_is_destroyed`; `shared/files/repositories/test_skill_sendmessage_names.py` — `test_should_ask_for_pronouns_when_the_dm_reads_the_labs_section` |
| 9.10-3 | `shared/domain/entities/test_config.py` — `test_should_read_they_them_when_a_term_set_entry_has_no_pronouns`, `test_should_read_the_pronouns_whichever_form_the_value_holds`; `shared/config/test_load_config.py` — `test_should_read_the_name_when_a_term_set_entry_is_a_bare_string`, `test_should_refuse_cf608_when_a_term_set_entry_has_pronouns_that_are_not_a_string`; `shared/domain/rules/test_display_names.py` — `test_should_read_the_users_pronouns_when_the_term_set_names_them`, `test_should_read_they_them_when_the_user_entry_has_no_pronouns`; `shared/files/repositories/test_skill_sendmessage_names.py` — `test_should_read_pronouns_with_the_names_when_a_role_skill_is_read` |

## Implementation Notes

- **Loader.** `_load_term_set` keeps the stored value per fixed id instead of flattening it to a string,
  so `TermSet.pronouns` can read it. `display_names` still normalises through `name_of`. A non-string or
  blank `pronouns` is `CF608` naming `names.<id>.pronouns`, before a reader sees the entry.
- **Shipped sets.** All nine entries in each set are objects. Teyvat uses the character's pronouns where
  the set knows them (`Neuvillette` he/him, `Nahida` she/her, `Zhongli` he/him) and `they/them` for the
  Factory, the terms and `Asmoday`; the Enterprise set uses `they/them` throughout. The User entry is
  `they/them` in both sets, and the loader never derives a pronoun from a name.
- **Naming prompt.** The PRD text stays the prefix of each prompt; the same sentence then asks for each
  member's name with its pronouns and says an unclear character reads `they/them`.
- **Lab request.** `_lab_names` reads `lab` as a string and `dev`/`validator` as a string or
  `{name, pronouns}`, normalising through `name_of`/`pronouns_of`. `request.submitted` keeps the three
  display names as strings, which is the shape `P_REQUEST_SUBMITTED` holds; the pronouns go to
  `lab.created`, which already allowed the two optional fields.
- **Addressing.** The common `SendMessage` clause in the seven Role skills now reads the pronouns beside
  the Term Set name, reads `dev_pronouns`/`validator_pronouns` from `lab.created`, addresses a peer as
  `Name (pronouns)`, and names the User's entry with `they/them` fallback. G2 is honored: `contacts.json`
  keeps fixed ids and no new render surface exists.
- **Clause 31.** The design change for the `lab-create` object form was already on `main`; this Story
  adds no design edit.

## Verification

Branch `feat/9-10-pronouns`, from `main` at `c787d40c`.

**Red before the fix.** The first failing test
`test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load` failed against the pre-change
Term Sets:

```text
assert {'teyvat': ['factory', 'operations-director', ...], ...} == {'teyvat': [], 'enterprise': []}
1 failed, 1 passed, 40 deselected in 17.09s
```

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6701 passed, 0 failed** (6 min 37 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.10-1 | PASS — both shipped sets hold an object per name with a non-empty pronoun, and the shipped-set test names any bare entry |
| 9.10-2 | PASS — the prompt asks for pronouns; `lab.created` records both values, `they/them` for a bare name |
| 9.10-3 | PASS — the User reads the entry's value or `they/them`; no path infers a pronoun from a name |

**UAT:** `TC-9.10-01` is `NOT RUN` (drivable, unscheduled). Scenarios 1-2 read the installed Term Sets
and drive `lab-create` through the `story-3-7` harness; scenario 3, the Agent's own words in a live
court, is BLOCKED until a court runs. No VM and no `tests/uat/run/` folder was used.

**Not proven:** a live Agent turn that writes `Name (pronouns)` in a message and a PR body.
