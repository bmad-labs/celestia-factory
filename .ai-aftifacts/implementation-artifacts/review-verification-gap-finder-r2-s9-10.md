# Review — Round 2, Verification Gap Finder — Story 9.10

- Object: `git diff 860edaaf..9945f7c2` on `feat/9-10-pronouns`; context `c787d40c..9945f7c2`.
- Story: `epics.md:2444-2459`, CAP-10, FR-37, D20.
- Lens: verification gaps only. No file of the object was changed. Mutations ran in a detached
  worktree at `9945f7c2` under the approved temp folder, reset after each one.

## Checks run

| Check | Result |
| --- | --- |
| 14 new tests, each reverted | 11 checked by mutation; 3 skill-text tests read only. See the table below. |
| Prompt sentence removed from `teyvat.toml` | `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships[teyvat]` **failed** at `runtime/config/test_default_config.py:184`. F1 of round 1 is closed. |
| Dev/validator pronoun swap in `lab.created` | `test_should_record_both_pronouns_when_a_lab_is_created` **failed** (`:2139`). F2 of round 1 is closed. The same swap in `_check_same_lab` still passes; see F3. |
| Submitted-identity test | It asserts `CF104`, but the error comes from the JSONL duplicate-id guard, not from the identity check. With the identity hunk reverted it **still passed**. See F2. |
| Record count 6715 | `pytest --collect-only -q` prints **6715 tests collected**, which matches `spec-…:97`. The 6 min 32 s run was not repeated. |
| UAT case updated | Yes. New precondition prints `9` (verified on `teyvat.toml`); scenario 2 sends validator `he/him` and expects `Ganyu (he/him)`; the set list is directory-derived. |
| Removed helpers | `user_pronouns`, `lab_pronouns`, `LAB_MEMBER_PRONOUNS`, `TermSet.pronouns`: no import, reference, or test anywhere under `runtime/`, `skills/`, `tests/`. Only reports and `.pytest_cache` name them. No gap. |

New tests and their revert result:

| # | Test | Reverted fix | Result |
| --- | --- | --- | --- |
| 1 | `test_should_record_each_member_as_name_and_pronouns…` | `_submitted_names` loop | failed |
| 2 | `test_should_refuse_cf104_when_a_retry_changes_a_pronoun` | identity tuple in `_check_same_lab` | **passed** (fails only with the record shape also reverted) |
| 3 | `test_should_refuse_cf101_when_a_replay_changes_a_pronoun` | identity tuple in `_check_same_lab` | failed |
| 4 | `test_should_refuse_cf101_when_a_lab_pronoun_is_longer_than_forty_characters` | `pronouns_are_valid` guard in `_lab_names` | failed |
| 5 | `test_should_refuse_cf101_when_a_lab_pronoun_is_not_a_pair` | same guard | failed |
| 6 | `test_should_strip_a_padded_pronoun_when_a_term_set_entry_holds_one` | `.strip()` in `pronouns_of` | failed |
| 7 | `test_should_refuse_cf608_when_a_term_set_entry_has_blank_pronouns` | loader blank check | failed |
| 8 | `test_should_refuse_cf608_when_a_term_set_entry_has_a_pronoun_that_is_not_a_pair` | loader pair check | failed |
| 9 | `test_should_refuse_cf608_when_two_term_set_entries_share_a_display_name` | loader duplicate check | failed, but it does not pin the normalization (F4) |
| 10 | `test_should_answer_whether_the_value_is_a_pronoun_form_when_it_is_read` | `pronouns_are_valid` | derived directly from the subject; no separate mutation |
| 11 | `test_should_read_pronouns_with_the_names_when_a_role_skill_is_read` | clause text | literal substring; a removal fails by construction, not run |
| 12 | `test_should_read_the_pronouns_at_boot_when_every_role_skill_is_read` | boot line | literal substring; not run |
| 13 | `test_should_ask_for_pronouns_when_the_dm_reads_the_labs_section` | Labs section text | literal substring; not run |
| 14 | `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships` | prompt sentence | failed |

## Findings

### F1 — A replayed `lab-create` now writes `Name (pronouns)` as the Lab name and drops the pronouns

- **Severity: high**
- **Changed surface:** `runtime/celestia/modules/delivery/models/requests/execute_request_request.py:76`:
  `submitted[member] = f"{name_of(names.get(member))} ({pronouns_of(names.get(member))})"`
  The `request.submitted` record is the only input of the crash replay.
- **Impacted consumer:** `ReconcileRunsUseCase._replay` (`runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:129`,
  `if record.fields.get("action") not in BUILT_ACTIONS:`) reaches `_request_from` at `:172`,
  `params.update({name: fields[name] for name in REQUEST_FIELDS if name in fields})`, and `REQUEST_FIELDS`
  includes `names` (`:34`). `BUILT_ACTIONS` includes `LAB_CREATE`
  (`execute_request_usecase.py:164`).
- **Existing test evidence:** the only `request.submitted` names assertion is
  `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:2161`, which checks the
  `Name (pronouns)` shape and no consumer. `test_reconcile_runs_usecase.py` builds only a `merge` record
  (`MERGE_FIELDS`, `:457`); `grep -n "lab-create" test_reconcile_runs_usecase.py` finds nothing, and
  `grep -rln "_request_from\|replay" tests/e2e tests/smoke` finds nothing. No test runs a lab-create
  record through `_request_from` or `_lab_names`.
- **Missing verification:** a test that a replayed lab-create reproduces the request's `{name, pronouns}`
  objects.
- **Demonstration:** run at `9945f7c2`:
  `_submitted_names({"lab": "Liyue", "dev": {"name": "Keqing", "pronouns": "she/her"}, "validator": {"name": "Ganyu", "pronouns": "he/him"}})`
  gives `{'lab': 'Liyue', 'dev': 'Keqing (she/her)', 'validator': 'Ganyu (he/him)'}`; `_request_from` on
  that record then `_lab_names` gives
  `({'lab': 'Liyue', 'dev': 'Keqing (she/her)', 'validator': 'Ganyu (he/him)'}, {'lab': 'they/them', 'dev': 'they/them', 'validator': 'they/them'})`.
  A crash after `request.submitted` and before `request.done` is exactly what `_replay` exists for
  (`:118-125`). With no `lab.created`, the retry opens the Lab with `dev_name = "Keqing (she/her)"` and
  `they/them`, so the DM cannot address it by bare name and the pronouns are lost. With `lab.created`
  present, `_check_same_lab` compares `("Liyue", "Keqing", "Ganyu", "she/her", "he/him")` against
  `("Liyue", "Keqing (she/her)", "Ganyu (he/him)", "they/them", "they/them")` and raises `CF101` on every
  loop, so the request never gets its `request.done`.
- **Consequence:** the Story's own defect returns through the crash path: a Lab Agent is addressed as
  `Keqing (she/her)` with no pronouns, or the request is refused forever. All tests stay green.
- **Disposition:** patch — add
  `test_should_replay_a_lab_create_with_the_same_names_and_pronouns_when_no_outcome_names_it` to
  `test_reconcile_runs_usecase.py`, feeding a `request.submitted` lab-create row through `_case` and
  asserting the replayed request's `names` still holds `{"name": …, "pronouns": …}`. Keep the record shape
  only if `_request_from` rebuilds the object form.

### F2 — The submitted-identity test asserts `CF104` from the record writer, so it passes when the identity check is reverted

- **Severity: medium**
- **Changed surface:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1703-1704`:
  `create.pronouns["dev"],` / `create.pronouns["validator"],`, added to the `_check_same_lab` tuple.
- **Impacted consumer:** a DM retry of a Lab-create that changes a pronoun.
- **Existing test evidence:** `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:2168`
  `test_should_refuse_cf104_when_a_retry_changes_a_pronoun` asserts
  `caught.value.error_code is ErrorCode.REQUEST_ID_REUSED`. The retry writes a second `request.submitted`
  with the same id and other fields; `runtime/celestia/shared/files/repositories/jsonl_record_repository.py:80`
  raises `CF104` there. `spec-…:124` claims this test fails when the identity fix is reverted.
- **Missing verification:** a positive test of the pronoun comparison itself.
- **Demonstration:** reverting only the two added lines of `_check_same_lab` leaves
  `test_should_refuse_cf104…` **passing** (mutation run: `1 failed` — the `CF101` sibling — `2 passed`).
  It fails only when
  the `_submitted_names` hunk is also reverted (`DID NOT RAISE`), because then the second record's fields
  match. The pronoun identity check is protected only by the sibling `CF101` test.
- **Consequence:** the spec's proof row points at a test that cannot fail for the reason it names. A later
  edit that drops `create.pronouns[...]` from the comparison keeps this test green and contradicts the
  record.
- **Disposition:** patch — rename the row and the test to what they pin ("a corrected retry reuses the id
  and is other input"), and point the spec's "Submitted identity" row at
  `test_should_refuse_cf101_when_a_replay_changes_a_pronoun`.

### F3 — The identity check's dev/validator mapping is unobserved: a source swap still passes

- **Severity: medium**
- **Changed surface:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1703-1704`,
  the positions of `create.pronouns["dev"]` and `create.pronouns["validator"]`.
- **Impacted consumer:** `_check_same_lab` (`:1688`) deciding whether a retry is the same Lab.
- **Existing test evidence:** `test_should_refuse_cf101_when_a_replay_changes_a_pronoun`
  (`test_execute_request_usecase.py:2182`) seeds the first Lab from `_lab_request()` with `LAB_NAMES`
  (`:2008`, `{"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}`, no pronouns), so both recorded
  pronouns are `they/them` and the two positions are indistinguishable. `changed` sets `dev` to `she/her`
  and leaves `validator` bare, so either ordering still differs from `(they/them, they/them)`.
- **Missing verification:** a case with two different recorded pronouns.
- **Demonstration:** swapping the two entries of `asked` in `_check_same_lab` and running the test:
  `2 passed, 323 deselected`. A retry that swaps the members' pronouns (recorded `she/her`/`he/him`,
  retry `he/him`/`she/her`) is then accepted as the same Lab.
- **Consequence:** the wrong Agent's pronouns are fixed as the Lab's, and the retry guard does not see it.
- **Disposition:** patch — seed a `lab.created` with `dev_pronouns="she/her"` and
  `validator_pronouns="he/him"`, replay a request that swaps them, and assert `CF101`.

### F4 — The duplicate display-name test repeats one literal name, so the name-key normalization is unpinned

- **Severity: low**
- **Changed surface:** `runtime/celestia/shared/config/load_config.py:177`:
  `key = lab_name_key(name)` (NFC, format characters removed, case-folded;
  `shared/domain/rules/lab_slot.py:50-56`).
- **Impacted consumer:** `load_config` on an authored Term Set.
- **Existing test evidence:** `runtime/celestia/shared/config/test_load_config.py:606-624` writes
  `architect = { name = "Nahida", pronouns = "he/him" }` beside `po = "Nahida"`, an exact duplicate.
- **Missing verification:** a duplicate that differs only in case or an invisible character.
- **Demonstration:** replace `key = lab_name_key(name)` with `key = name`; the test still passes
  (`2 passed` in the mutation run). So a Term Set with `Nahida` and `nahida` passes the loader, and the
  runtime's `lab_name_key` then treats them as one name.
- **Consequence:** the loader can ship two names that look the same to the User, the case the rule's own
  docstring names.
- **Disposition:** defer — the shipped sets hold no such pair. Close it by parametrizing the fixture with
  `"NAHIDA"` (or `"Nahi\u200bda"`) and asserting the same `CF608` message.

### F5 — A bare-string member's `they/them` in `request.submitted` is unobserved

- **Severity: low**
- **Changed surface:** `runtime/celestia/modules/delivery/models/requests/execute_request_request.py:76`,
  the `pronouns_of(...)` fallback for a bare string.
- **Impacted consumer:** a DM that names a member with a bare string; the record then reads
  `Ganyu (they/them)`.
- **Existing test evidence:** the only names assertion (`test_execute_request_usecase.py:2161`) sends two
  objects with pronouns. `test_should_record_they_them_when_a_lab_member_has_no_pronouns` (`:2197`)
  checks only the `lab.created` fields.
- **Missing verification:** the submitted string for a bare name.
- **Demonstration:** change the fallback to `name_of(...)` alone (no suffix) for a bare string; every test
  stays green, and an Agent reading `request.submitted` sees `Ganyu` with no pronoun.
- **Consequence:** the prose form is missing for the exact case the fallback exists for.
- **Disposition:** patch — in `test_should_record_they_them_when_a_lab_member_has_no_pronouns`, assert
  `submitted.fields["names"] == {"lab": "Liyue", "dev": "Keqing (they/them)", "validator": "Ganyu (they/them)"}`.

## Other findings

- None outside the gaps above.
