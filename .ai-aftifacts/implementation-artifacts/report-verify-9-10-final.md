# Verify report — Story 9.10, final

Story: 9.10 Agents address each other correctly (`epics.md:2444-2459`; CAP-10 `SPEC.md:135-145`; FR-37;
D20). Branch `feat/9-10-pronouns`, head `fc54119a`, base `main` at `c787d40c`; round-2 fix `fc54119a`.
Verifier `verifier-9-10`, independent of the builder.

**Verdict: PASS. Safe to merge.** All four gates match the record (`6730 passed`), the four targeted
mutations turn red, and F1 from round 2 is closed: `request.submitted` keeps bare names plus the two
pronoun fields, `_request_from` rebuilds the object form, and an old record replays unchanged. AC1-AC3
hold. One low note on stale record prose (F1).

## Gates

Run from the repo root on `fc54119a`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6730 passed in 400.00s (0:06:39)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Design package: `python3 tools/render_records.py` printed `rendered 41` and left `git status` clean, so
`request.submitted.md` and the record schemas match their sources. The design `P_REQUEST_SUBMITTED`
schema is byte-identical to the runtime copy.

## Mutations (own export)

Export: detached worktree at `fc54119a` under the approved temp folder, removed after the checks. Each
mutation was reverted with `git checkout -- runtime` before the next one.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | submitted re-renders names: `submitted_fields` writes `Name (pronouns)` and drops the two fields (`execute_request_request.py:61-65`) | **2 failed** | `test_should_record_the_names_bare_and_the_pronouns_beside_them_when_a_lab_is_created`, `test_should_accept_a_lab_create_when_its_submitted_record_is_replayed` |
| 2 | identity drops the pronouns: the `dev_pronouns`/`validator_pronouns` fields no longer emit | **2 failed** | the same record test, `test_should_refuse_cf104_when_a_retry_changes_a_pronoun` |
| 3 | swapped mapping: `dev_pronouns` ← validator value and back in `lab.created` (`execute_request_usecase.py:1639-1641`) | **1 failed** | `test_should_record_both_pronouns_when_a_lab_is_created` (`she/her` vs `he/him`) |
| 4 | pair guard refuses: `pronouns_are_valid` restored to the slash-form regex | **7 failed** | the five `test_should_answer_whether_the_value_fits_the_pronoun_field_when_it_is_read` rows for single words, spaces, qualifier, non-ASCII and 40 chars; `test_should_accept_a_pronoun_the_schema_allows_when_it_is_not_a_pair`; `test_should_record_a_pronoun_the_prompt_allows_when_it_is_not_a_pair` |

## Final checks

| Item | Read |
| --- | --- |
| Replay bare names + pronoun fields | `submitted_fields` writes `names` through `name_of` and adds `dev_pronouns`/`validator_pronouns` (`execute_request_request.py:61-66`); `P_REQUEST_SUBMITTED` and its md gain both optional fields (`schemas/02-factory-records/P_REQUEST_SUBMITTED.schema.json:50-61`) |
| `_request_from` rebuild | It turns the bare names plus the two fields back into `{name, pronouns}` for `dev`/`validator` and keeps `carry_pronouns` (`reconcile_runs_usecase.py:175-195`); tests `test_reconcile_runs_usecase.py:500`, `:529` |
| Old record | A record without the two fields sets `carry_pronouns=False` (`execute_request_request.py:32`, `reconcile_runs_usecase.py:189-191`), so the replayed ask writes the same record and keeps its identity; `test_execute_request_usecase.py:2221` |
| `CF104` identity | A retry with a changed pronoun is other input (`test_execute_request_usecase.py:2169`); a new id with a changed pronoun is `CF101` and the message prints both values (`:2193`) |
| Swapped mapping | `lab.created` writes each member's own pronoun (`execute_request_usecase.py:1639-1641`); a matching replay with distinct values is accepted (`test_execute_request_usecase.py:2243`); mutation 3 red |
| Pair guard | The domain rule is the schemas' 1-to-40-character string (`config.py:136-140`); a prompt-legal `she/her (preferred)` is recorded (`test_execute_request_usecase.py:2281`, `test_load_config.py:583`); mutation 4 red |
| Parentheses | A member name holding `(` or `)` is `CF101` with a message naming the prose form (`execute_request_usecase.py:1875-1882`); test `test_execute_request_usecase.py:2264` |
| Whitespace | `name_of` strips both forms (`config.py:114-119`); the loader refuses a whitespace-only name as `CF608` (`test_load_config.py:624`); Lab names store without surrounding space (`test_execute_request_usecase.py:2790`) |
| UAT sets | Scenario 1 reads the two shipped sets, fails on a missing entry, an empty User value or an absent prompt sentence (`TC-9.10-01...md:67-89`); label `NOT RUN` at `test-plan.md:637` |

## AC re-check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.10-1 | PASS | Both shipped sets hold 9 entries with a non-empty pronoun; the shipped-set test derives the directory list and names a bare entry (`test_load_config.py:433-448`); the prompt test asserts the exact sentence and the `<character>` example (`test_default_config.py:184-188`) |
| 9.10-2 | PASS | The prompt asks for each member's name with its pronouns; `lab.created` records both values, `they/them` for a bare name; `request.submitted` carries the identity beside the bare names; replay rebuilds it; mutations 1-3 red |
| 9.10-3 | PASS | `pronouns_of` falls back to `they/them` (`config.py:126-133`); a non-string, blank or over-40 pronoun is `CF608` at load and `CF101` at the request; a member name with parentheses is refused; all 7 skills read the User entry or `they/them`, never a guess (`test_skill_sendmessage_names.py:54-78`) |

## Findings

**F1 — low (record only). The spec's "Fix round 1" table still describes the superseded submitted
identity.** Its "Submitted identity" row says `request.submitted` keeps `Name (pronouns)` and names
`test_should_record_each_member_as_name_and_pronouns_when_a_lab_is_created`
(`spec-9-10...md:132-145`), a test that no longer exists, and its "Two-set list" row says the UAT case is
directory-derived while round 2 made it the explicit two sets. The "Fix round 2" table below it is
correct. Change the round-1 row to point at the round-2 row, or delete it, so the record's latest state
is unambiguous. No code change needed.

**Safe to merge?** Yes. Gates are `6730 passed`; F1 from round 2 is closed and proven red under the four
mutations; AC1-AC3 hold; the design package renders clean.

## Round 3 addendum — head `d608086b`

Head `d608086b`, from round 2 `fc54119a`; the design proposal commit `32882d01` adds clause C32.
Verifier `verifier-9-10`, independent of the builder.

**Verdict: PASS. Safe to merge.** All four gates green (`6738 passed`), the four round-3 mutations red,
the Term Set address-form refusals and the both-or-neither pronoun pair hold, and the old round-2
submitted shape is refused with a sentence instead of being replayed.

### Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6738 passed in 402.37s (0:06:42)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Design package: `python3 tools/render_records.py` printed `rendered 41` and left `git status` clean, so
the added `dependentRequired` is in both the design source and the generated `request.submitted.md`
surface; the runtime schema copy is byte-identical.

### Mutations (own export)

Detached worktree at `d608086b`, removed after the checks; each mutation reverted with
`git checkout -- runtime`.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | prose-form name accepted: the `(`/`)` refusal removed from `_load_term_set` (`load_config.py:184-189`) | **1 failed** | `test_should_refuse_cf608_when_a_term_set_display_name_holds_the_prose_form` (`:625`) |
| 2 | partial pair dropped: `_request_from` treats one held pronoun field as none (`reconcile_runs_usecase.py:193-196`) | **1 failed** | `test_should_refuse_a_row_with_one_pronoun_field_when_it_is_rebuilt` (`:2267`) |
| 3 | blank accepted: the blank-pronoun refusal removed (`load_config.py:208-212`) | **2 failed** | `test_should_refuse_cf608_when_a_term_set_entry_has_blank_pronouns` for `""` and `"   "` (`:563`) |
| 4 | old shape replayed: the round-2 `Name (pronouns)` refusal removed (`reconcile_runs_usecase.py:199-209`) | **1 failed** | `test_should_refuse_a_previous_name_pronouns_row_when_it_is_rebuilt` (`:2243`) |

### Final checks

| Item | Read |
| --- | --- |
| Term Set name refusal | The loader checks the raw value is a string (`load_config.py:171-177`), refuses a blank or zero-width-only name through `lab_name_key` (`:178-183`), refuses any `(` or `)` (`:184-189`), refuses a duplicate, and stores the trimmed name (`:195-219`). Tests `test_load_config.py:625`, `:646`, `:667` |
| Both-or-neither pair | `P_REQUEST_SUBMITTED` has `dependentRequired` both ways (`P_REQUEST_SUBMITTED.schema.json:72-79`); the repository refuses a partial pair (`test_jsonl_record_repository.py:571`); `_request_from` refuses one field with a sentence (`reconcile_runs_usecase.py:189-197`) |
| Blank / whitespace `CF608` | `pronouns=""` and `pronouns="   "` both refuse (`load_config.py:206-212`; test `test_load_config.py:563`) |
| Old shape refused | A round-2 `Name (pronouns)` row raises `CF101` naming `names.<member>` and asks for a new ask (`reconcile_runs_usecase.py:198-209`; test `test_execute_request_usecase.py:2243`) |
| Docstrings | `pronouns_of` states the 1-to-40 rule (`config.py:123-133`), `pronouns_are_valid` names both schemas (`:136-140`), `_check_same_lab` names the two pronoun values (`execute_request_usecase.py:1688-1689`), and `_request_from` states the old-shape refusal (`reconcile_runs_usecase.py:176-181`) |

### AC re-check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.10-1 | PASS | Both shipped sets hold 9 entries with a non-empty pronoun; the loader now also refuses a Term Set name that renders as an address; the shipped-set and prompt tests are unchanged and green |
| 9.10-2 | PASS | Prompt asks for pronouns; `lab.created` records both; `request.submitted` keeps bare names plus a both-or-neither pronoun pair; `_request_from` rebuilds the exact object form; mutations 2 and 4 red |
| 9.10-3 | PASS | `pronouns_of` falls back to `they/them`; blank, non-string or over-40 pronouns are `CF608`; parentheses names are refused at load and at the request; the 7 skills pin the User fallback |

### Findings

**F1 — still low (record only).** The spec's "Fix round 1" table still records the superseded
`Name (pronouns)` submitted identity and names a deleted test (`spec-9-10...md:132-145`); round 3 now
explicitly refuses that shape, so the row is doubly stale. The round-2 and round-3 tables are correct.
Fold the round-1 row into round 2, or delete it.

**Safe to merge?** Yes. Gates are `6738 passed`, the four round-3 mutations are red, the address-form
name refusal and the pronoun-pair invariant hold, and the design package renders clean.

