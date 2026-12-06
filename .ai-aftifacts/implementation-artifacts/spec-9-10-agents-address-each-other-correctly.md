---
id: '9.10'
title: 'Agents address each other correctly'
status: 'in-review'
epic: '9'
review_loop_iteration: 3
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
| 9.10-1 | `shared/config/test_load_config.py` — `test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load`, `test_should_name_the_entry_without_pronouns_when_a_term_set_holds_a_bare_name`; `runtime/config/test_default_config.py` — `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships` |
| 9.10-2 | `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_record_both_pronouns_when_a_lab_is_created` (distinct values), `test_should_record_they_them_when_a_lab_member_has_no_pronouns`, `test_should_record_the_names_bare_and_the_pronouns_beside_them_when_a_lab_is_created`, `test_should_refuse_cf104_when_a_retry_changes_a_pronoun`, `test_should_refuse_cf101_when_a_replay_changes_a_pronoun`, `test_should_accept_a_lab_create_when_its_submitted_record_is_replayed`, `test_should_accept_an_old_submitted_lab_create_without_pronoun_fields_when_it_is_replayed`, `test_should_accept_a_replay_when_each_members_pronouns_match_their_own_name`, `test_should_refuse_cf101_when_a_member_name_holds_the_prose_form`; `modules/delivery/usecases/test_reconcile_runs_usecase.py` — `test_should_replay_a_lab_create_with_its_pronouns_when_no_outcome_names_it`, `test_should_replay_an_old_lab_create_without_pronouns_when_no_outcome_names_it`; `shared/files/repositories/test_skill_sendmessage_names.py` — `test_should_ask_for_pronouns_when_the_dm_reads_the_labs_section` |
| 9.10-3 | `shared/domain/entities/test_config.py` — `test_should_read_they_them_when_a_term_set_entry_has_no_pronouns`, `test_should_read_the_pronouns_whichever_form_the_value_holds`, `test_should_answer_whether_the_value_fits_the_pronoun_field_when_it_is_read`; `shared/config/test_load_config.py` — `test_should_read_the_name_when_a_term_set_entry_is_a_bare_string`, `test_should_strip_a_padded_pronoun_when_a_term_set_entry_holds_one`, `test_should_refuse_cf608_when_a_term_set_entry_has_pronouns_that_are_not_a_string`, `test_should_refuse_cf608_when_a_term_set_entry_has_blank_pronouns`, `test_should_accept_a_pronoun_the_schema_allows_when_it_is_not_a_pair`, `test_should_refuse_cf608_when_a_term_set_entry_has_pronouns_longer_than_forty_characters`, `test_should_refuse_cf608_when_a_term_set_entry_has_a_blank_display_name`, `test_should_refuse_cf608_when_two_term_set_entries_share_a_display_name`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_record_a_pronoun_the_prompt_allows_when_it_is_not_a_pair`; `shared/files/repositories/test_skill_sendmessage_names.py` — `test_should_read_pronouns_with_the_names_when_a_role_skill_is_read`, `test_should_read_the_pronouns_at_boot_when_every_role_skill_is_read` |

## Implementation Notes

- **Loader.** `_load_term_set` keeps the stored value per fixed id instead of flattening it to a string.
  `display_names` normalises through `name_of`, which strips both forms; `pronouns_of` strips a value and
  falls back to `they/them`. A non-string, blank, too-long, whitespace-only, zero-width-only or
  duplicate-name entry is `CF608` naming the file and key, before a reader sees the entry; a name that
  holds `(` or `)` is also refused, so a Term Set cannot take a member's `Name (pronouns)` prose form.
  The stored name is trimmed. The pronoun rule is the schemas' rule: a string of 1 to 40 characters,
  so a prompt-legal value such as `she/her (preferred)` loads.
- **Shipped sets.** All nine entries in each set are objects. Teyvat uses the character's pronouns where
  the set knows them (`Neuvillette` he/him, `Nahida` she/her, `Zhongli` he/him) and `they/them` for the
  Factory, the terms and `Asmoday`; the Enterprise set uses `they/them` throughout. The User entry is
  `they/them` in both sets, and the loader never derives a pronoun from a name.
- **Naming prompt.** The PRD text stays the prefix of each prompt; the same sentence then asks for each
  member's name with its pronouns. The Teyvat example uses the placeholder `<character>`, never a banned
  Role name.
- **Lab request.** `_lab_names` reads `lab` as a string and `dev`/`validator` as a string or
  `{name, pronouns}`, normalising through `name_of`/`pronouns_of`. A pronoun is refused `CF101` in the
  domain only when it is not a 1-to-40-character string, the same rule both schemas hold; a member name
  that holds parentheses is refused `CF101`, so the prose form cannot collide with a bare name.
  `request.submitted` keeps `names` bare and carries `dev_pronouns`/`validator_pronouns` beside it;
  `_request_from` rebuilds the `{name, pronouns}` shape from those fields, so a crash replay writes the
  same record. An old main-era record without the fields replays with bare names and no pronoun fields.
  A row that holds one pronoun field, or the round-2 `Name (pronouns)` names, is refused with a sentence
  naming the shape rather than silently dropped. A corrected retry is other input (`CF104`); a replay
  with a new request id and a changed pronoun is `CF101`, and its message prints the pronouns.
  `lab.created` keeps the two fields apart.
- **Record schema.** `P_REQUEST_SUBMITTED` gains the two optional pronoun fields beside `names`, required
  together or not at all; the generated `request.submitted.md` lists them.
- **Addressing.** The common clause in the seven Role skills reads the pronouns beside the Term Set name,
  reads `dev_pronouns`/`validator_pronouns` from `lab.created` with a `they/them` fallback for an older
  row, and uses `they/them` for an absent User entry. It says `SendMessage` takes the bare display name;
  `Name (pronouns)` is the prose form in the message text, never the `to` value. G2 is honored:
  `contacts.json` keeps fixed ids and no new render surface exists.
- **No readers.** The round-1 fix deleted `user_pronouns`, `lab_pronouns` and `TermSet.pronouns`: they had
  no production caller. AC3 is proven by the loader rule, `pronouns_of` and the skill text.
- **Clause 31.** The design change for the `lab-create` object form was already on `main`. The round-2
  fix adds the two pronoun fields to `P_REQUEST_SUBMITTED` so the submitted record can carry them beside
  the bare names.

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
| 3 | `pytest` | **6738 passed, 0 failed** (6 min 46 s) |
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

## Fix round 1

All gates green on the fix commit: `ruff format --check` 1151 files, `ruff check` clean,
`pytest` 6715 passed, `node --test` 37 pass. UAT case updated (names-section count, distinct pronouns,
directory-derived set list); no design or harness edit.

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| SendMessage takes the bare name | the clause separates prose from the `to` argument | `test_should_read_pronouns_with_the_names_when_a_role_skill_is_read` |
| Old Lab without pronouns | the clause and the DM validation step read `they/them`, never a guess | the same test; `test_should_name_the_relay_when_the_dm_reads_the_validation_section` |
| Submitted identity | `request.submitted` keeps `Name (pronouns)`, so a corrected retry is `CF104` | `test_should_record_each_member_as_name_and_pronouns_when_a_lab_is_created`, `test_should_refuse_cf104_when_a_retry_changes_a_pronoun`, `test_should_refuse_cf101_when_a_replay_changes_a_pronoun` |
| Prompt sentence | exact sentence assertion, not only the PRD prefix | `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships` |
| Distinct lab pronouns | dev `she/her`, validator `he/him` in the fixtures | `test_should_record_both_pronouns_when_a_lab_is_created` |
| Nahida example | Teyvat prompt uses `<character>` | `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships` |
| Dead readers | deleted `user_pronouns`, `lab_pronouns`, `TermSet.pronouns`; AC3 stays the loader rule, `pronouns_of` and skill text | not applicable; the deletion removes the symbols and their tests |
| Strip pronouns | `pronouns_of` and the loader store the stripped form | `test_should_read_the_pronouns_whichever_form_the_value_holds`, `test_should_strip_a_padded_pronoun_when_a_term_set_entry_holds_one` |
| Blank pronoun message | split "must be a string" from "must not be blank" | `test_should_refuse_cf608_when_a_term_set_entry_has_blank_pronouns` |
| 40-char guard | `pronouns_are_valid` in the domain, refused `CF101` in `_lab_names` | `test_should_refuse_cf101_when_a_lab_pronoun_is_longer_than_forty_characters` |
| Duplicate Term Set names | loader refuses a repeated display name as `CF608` | `test_should_refuse_cf608_when_two_term_set_entries_share_a_display_name` |
| Name-keyed `lab_pronouns` | removed with the dead readers | not applicable |
| Unguarded pronoun shape | `pronouns_are_valid` requires the `x/y` form | `test_should_refuse_cf608_when_a_term_set_entry_has_a_pronoun_that_is_not_a_pair`, `test_should_refuse_cf101_when_a_lab_pronoun_is_not_a_pair`, `test_should_answer_whether_the_value_is_a_pronoun_form_when_it_is_read` |
| UAT precondition count | counts the `[names]` section only | the case's own precondition |
| Boot line | boot step 4 is asserted | `test_should_read_the_pronouns_at_boot_when_every_role_skill_is_read` |
| Two-set list | both tests derive the set names from the directory | `test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load`, `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships` |
| Self-referential test | the bare-name path now runs through `load_config` | `test_should_name_the_entry_without_pronouns_when_a_term_set_holds_a_bare_name` |

## Fix round 2

All gates green on the fix commit: `ruff format --check` 1151 files, `ruff check` clean,
`pytest` 6730 passed, `node --test` 37 pass. `P_REQUEST_SUBMITTED` and its generated md gain the two
pronoun fields; no `epics.md` or harness edit.

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| Crash replay | `names` stays bare, `dev_pronouns`/`validator_pronouns` sit beside it, `_request_from` rebuilds the object form; an old record keeps bare names and no fields | `test_should_accept_a_lab_create_when_its_submitted_record_is_replayed`, `test_should_replay_a_lab_create_with_its_pronouns_when_no_outcome_names_it`, `test_should_replay_an_old_lab_create_without_pronouns_when_no_outcome_names_it` |
| CF104 identity | the record holds the pronouns beside the names; dropping them makes the retry identical, so no `CF104` fires | `test_should_record_the_names_bare_and_the_pronouns_beside_them_when_a_lab_is_created`, `test_should_refuse_cf104_when_a_retry_changes_a_pronoun` |
| `_check_same_lab` mapping | a matching replay with distinct pronouns must be accepted; a swapped mapping refuses it | `test_should_accept_a_replay_when_each_members_pronouns_match_their_own_name` |
| Domain pair guard | the rule is the schemas' 1-to-40-character string, so a prompt-legal value is recorded | `test_should_accept_a_pronoun_the_schema_allows_when_it_is_not_a_pair`, `test_should_record_a_pronoun_the_prompt_allows_when_it_is_not_a_pair`, `test_should_answer_whether_the_value_fits_the_pronoun_field_when_it_is_read` |
| Name with parentheses | a member name holding `(` or `)` is `CF101` | `test_should_refuse_cf101_when_a_member_name_holds_the_prose_form` |
| Whitespace-only names | `name_of` strips both forms and the loader refuses a blank name | `test_should_refuse_cf608_when_a_term_set_entry_has_a_blank_display_name`, `test_should_read_the_display_name_whichever_form_the_value_holds` |
| Domain rule vs schemas | one 1-to-40 rule in the domain and both schemas' bounds | the pair-acceptance tests above |
| Changed-pronoun message | the `CF101` message prints both pronouns | `test_should_refuse_cf101_when_a_replay_changes_a_pronoun` |
| UAT scenario 1 | reads the two shipped files, not every file in the product config | the case's own precondition and scenario |
| Replay log message | the warning names the request id, its action and the error | `test_should_name_the_action_when_a_replay_is_refused` |
| UAT user-set assumption | the case requires a non-empty User value, not `they/them` | the case's own scenario 1 |

## Fix round 3

All gates green on the fix commit: `ruff format --check` 1151 files, `ruff check` clean,
`pytest` 6738 passed, `node --test` 37 pass.

A `request.submitted` row in the round-2 `Name (pronouns)` shape is **refused**, not parsed: the
rebuild raises `CF101` with a sentence naming that shape, so a crash from the round-2 code asks for a
new ask instead of silently double-formatting. A row with one pronoun field is refused the same way,
and `P_REQUEST_SUBMITTED` makes the two fields depend on each other.

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| Term Set names | a `Name (pronouns)` form or any `(`/`)` is `CF608`; zero-width-only is blank `CF608`; stored names are trimmed | `test_should_refuse_cf608_when_a_term_set_display_name_holds_the_prose_form`, `test_should_refuse_cf608_when_a_term_set_display_name_is_only_zero_width`, `test_should_trim_a_padded_display_name_when_a_term_set_loads`, `test_should_refuse_cf608_when_a_term_set_entry_has_a_blank_display_name` |
| Pronoun pair | `P_REQUEST_SUBMITTED` requires both fields or neither; the rebuild refuses a partial pair instead of dropping both; values are stripped | `test_should_refuse_a_submitted_lab_create_with_one_pronoun_field_when_the_schema_is_read`, `test_should_refuse_a_row_with_one_pronoun_field_when_it_is_rebuilt`, `test_should_strip_a_padded_pronoun_when_a_lab_is_created` |
| Blank pronouns at load | a blank or whitespace `pronouns` is `CF608` before any request | `test_should_refuse_cf608_when_a_term_set_entry_has_blank_pronouns` (both `""` and `"   "`) |
| Old submitted row | the round-2 `Name (pronouns)` row is refused with a sentence naming the shape | `test_should_refuse_a_previous_name_pronouns_row_when_it_is_rebuilt` |
| Docstrings | `pronouns_of`, `pronouns_are_valid` and `_check_same_lab` state the current rules | the tests above; no separate wording test |
