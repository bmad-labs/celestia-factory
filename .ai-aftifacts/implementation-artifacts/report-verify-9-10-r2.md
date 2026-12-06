# Verify report — Story 9.10, round 2

Story: 9.10 Agents address each other correctly (`epics.md:2444-2459`; CAP-10 `SPEC.md:135-145`; FR-37;
D20). Branch `feat/9-10-pronouns`, head `9945f7c2`, base `main` at `c787d40c`; round-1 fix `9945f7c2`.
Verifier `verifier-9-10`, independent of the builder.

**Verdict: AC1-AC3 PASS, gates green, five mutations red. Not safe to merge yet: F1 is a regression in
crash recovery.** The round-1 fixes are real — the bare `to` name, the old-Lab `they/them`, the
submitted identity, the exact prompt sentence, distinct Lab pronouns, the `<character>` example, the
dead-helper removal and the new loader/Lab guards all hold. But putting `Name (pronouns)` into the
`request.submitted` `names` field breaks the replay that rebuilds a request from that record (F1).

## Gates

Run from the repo root on `9945f7c2`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6715 passed in 455.12s (0:07:35)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The count matches the record (`6715 passed`, +14 from round 1).

## Mutations (own export)

Export: detached worktree at `9945f7c2` under the approved temp folder, removed after the checks. Each
mutation was reverted with `git checkout --` before the next one.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | `Name (pronouns)` in `to`: the dev skill's clause says the `to` argument takes the `Name (pronouns)` form | **2 failed** | `test_should_read_pronouns_with_the_names_when_a_role_skill_is_read[dev]`, `test_should_contain_the_clause_for_its_class_when_every_role_skill_is_read` |
| 2 | no fallback: `opened.fields.get("dev_pronouns") or THEY_THEM` → the raw field in `_check_same_lab` (`execute_request_usecase.py:1695-1696`) | **3 failed** | `test_should_answer_done_without_creating_again_when_lab_created_already_holds_the_slot`, `test_should_start_the_missing_validator_when_the_replay_finds_no_session`, `test_should_start_the_validator_when_the_replay_finds_a_dead_registry_entry` |
| 3 | submitted drops pronouns: `_submitted_names` returns `name_of` only (`execute_request_request.py:74-77`) | **2 failed** | `test_should_record_each_member_as_name_and_pronouns_when_a_lab_is_created`, `test_should_refuse_cf104_when_a_retry_changes_a_pronoun` |
| 4 | prompt sentence removed: `Return each member's name with its pronouns (for example` deleted from `teyvat.toml` | **1 failed** | `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships[teyvat]` (round-1 F2 is closed) |
| 5 | swapped lab pronouns: `dev_pronouns` ← validator value and back (`execute_request_usecase.py:1639-1641`) | **1 failed** | `test_should_record_both_pronouns_when_a_lab_is_created` (the fixtures now use `she/her` / `he/him`) |

## Round-2 checks

| Item | Read |
| --- | --- |
| Bare `SendMessage` name | All 7 skills say the `to` argument takes the bare name and `Name (pronouns)` is the prose form (`test_skill_sendmessage_names.py:24-28`, `:54-66`); mutation 1 red |
| Old-Lab `they/them` | `_check_same_lab` reads a missing pronoun field as `they/them` (`execute_request_usecase.py:1695-1696`); the DM validation step says "when the row holds no pronoun, use `they/them` and never a guess" (`test_delivery_manager_skill_validation.py:35`); mutation 2 red |
| Submitted identity | `request.submitted` stores `dev`/`validator` as `Name (pronouns)` (`execute_request_request.py:68-77`); a corrected retry is `CF104`, and a new id with another pronoun is `CF101` (`test_execute_request_usecase.py:2168`, `:2182`); mutation 3 red. See F1 for the replay consequence |
| Exact prompt sentence | `test_default_config.py:184` asserts the sentence, not only the PRD prefix; mutation 4 red |
| Distinct Lab pronouns | dev `she/her`, validator `he/him` in the fixtures (`test_execute_request_usecase.py:2128-2141`); mutation 5 red |
| Nahida example | Teyvat's prompt example is `{ name = "<character>", pronouns = "she/her" }` (`teyvat.toml:9`, asserted `test_default_config.py:188`) |
| Dead helpers | `user_pronouns`, `lab_pronouns` and `TermSet.pronouns` are gone (`display_names.py`, `config.py`); `_open_labs` stays for `_lab_names` |
| Loader guards | Non-string, blank, non-pair and duplicate display names are `CF608` with distinct messages (`load_config.py:166-201`); `pronouns_of` strips (`config.py:126-137`) |
| Lab guards | `pronouns_are_valid` is the one shape rule (`config.py:140-146`), enforced in `_lab_names` as `CF101` (`execute_request_usecase.py:1879-1885`); the 40-char and non-pair tests pass |
| UAT case | `TC-9.10-01` counts the `[names]` section only, copies every shipped set, expects `she/her` / `he/him`, and derives the set list from the directory; label `NOT RUN` at `test-plan.md:637` |

## AC re-check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.10-1 | PASS | Both shipped sets hold 9 entries with non-empty `pronouns`; the test derives the set list from the directory and names any bare entry (`test_load_config.py:433-448`); `test_default_config.py:183-188` asserts every entry's value and the prompt sentence |
| 9.10-2 | PASS | Prompt asks for each member's name with its pronouns (`teyvat.toml:9-10`, `enterprise.toml:5-7`); `lab.created` records `dev_pronouns`/`validator_pronouns` (`execute_request_usecase.py:1639-1641`), `they/them` for a bare name; `request.submitted` keeps the `Name (pronouns)` identity; mutations 2, 3 and 5 are red |
| 9.10-3 | PASS | `pronouns_of` falls back to `they/them` (`config.py:126-137`); the loader refuses a non-pair or blank value as `CF608` (`load_config.py:179-200`); all 7 skills read the User's entry or `they/them` and the Lab record or `they/them`, never a guess (`test_skill_sendmessage_names.py:54-78`) |

## Findings

**F1 — high. A replay from `request.submitted` cannot rebuild a Lab create.** `_submitted_names` now
writes `"dev": "Keqing (she/her)"` (`execute_request_request.py:75-77`), and
`_request_from` takes `fields["names"]` verbatim (`reconcile_runs_usecase.py:168-173`). A
replay therefore passes the spelled string into `_lab_names`, where `name_of` reads it as the whole
name and `pronouns_of` falls back to `they/them` (`execute_request_usecase.py:1873-1888`). Proven with a
probe test on the rebuilt request: the replay answers `CF101` against the existing Lab (recorded
`Keqing` ≠ asked `Keqing (she/her)`); a crash before `lab.created` would instead create a member named
`Keqing (she/her)` with `they/them`. `LAB_CREATE` is in `BUILT_ACTIONS`, so `_replay` does reach this
path. Fix by teaching `_request_from` to parse back `Name (pronouns)` into `{name, pronouns}` (one
small parser plus a reconcile test), or by keeping the submitted `names` bare and carrying the
pronouns in separate fields. Until then a crashed `lab-create` is lost.

**F2 — low. The `CF101` replay message omits the pronoun.** `_check_same_lab` compares six fields but
prints only `recorded[0..3]` and `asked[0..3]` (`execute_request_usecase.py:1707-1709`). A refusal
caused by a changed pronoun says the names match when they do, so the DM cannot see the cause. Print
the pronouns too.

**F3 — low. UAT scenario 1 assumes every shipped set's User entry is `they/them`.**
`grep -c ' they/them True'` compared with the shipped-set count
(`TC-9.10-01-agents-address-each-other-correctly.md:90-95`) fails if a future set names the User with
other pronouns. Compare each set's actual value instead.

**Safe to merge?** No, not until F1 is fixed. AC1-AC3 hold and the five mutations are red, but the round-1
submitted identity regresses the replay path. F2 and F3 can follow.
