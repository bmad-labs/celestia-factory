# Build report — Story 8.2, round 2 fixes

**Branch**: `feat/8-2-po-asks-first`, base `81a3a61`  
**Round 2 fix commit**: `a1d7d247b081c6dc5ce88118659ed41dd2d3dc98` —
`fix(po): read the answer against the question before the plan opens`  
**Previous head**: `c4e3c2f`  
**Triage**: `.ai-aftifacts/implementation-artifacts/triage-8-2-r2.md`, rows D1-D7.

Two files changed: `skills/factory-po/SKILL.md` and
`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`. No production Python.

## Per id

| id | What I did | Where |
| --- | --- | --- |
| D1 | The loop's step 2 is new: "Read the answer against the question, unit by unit. An answer that refuses, drops or changes a unit is not an approval of that unit. Plan only the units the User agreed to; restate the rest in your pane and wait again." The opening sentence now says the plan merges after the User **agreed**, and step 3 opens the PR only for "those units". | `SKILL.md:412`, `:421-423`, `:424` |
| D2 | Boot step 1 now reads the note for a split question, checks `celestia records tail --record decision --n 5`, and asks the question again in the pane before any other step when no record covers the unit at the head the note names. | `SKILL.md:19-22` |
| D3 | Step 3 (new numbering) handles the existing PR: `celestia pr open` answers the existing PR without rewriting its body (`open_pr_usecase.py:70-72`), so the PO posts the new read-back with `celestia comment` and states that the body is from the earlier attempt. Deviation from the triage's "update its body": no command edits a PR body, and `gh` writes are denied by the guard (`TC-1.10-02`). | `SKILL.md:424-428` |
| D4 | Step 4 says: read the head with `git rev-parse HEAD`, "Pass the full 40-character SHA, never the short form", and the `sha` field is "that 40-character head". Deviation: the triage named `celestia pr show`, which does not exist in the catalogue; `git rev-parse HEAD` is the accepted read. | `SKILL.md:429-434` |
| D5 | Step 4 names `request_id` with a per-head shape, `po:decision:<unit>:<first 7 characters of the head>`, and ends "One record, at that head, with one `request_id`: a new head takes a new one." | `SKILL.md:430-435` |
| D6 | Step 1: "One question at a time: while one waits, a second split's question waits too." | `SKILL.md:418-419` |
| D7 | New step 5 gives the two record refusals: `CF101` is a missing or malformed field, a short `sha` usual, fix it and call again with the same `request_id`; `CF104` means the `request_id` was used with other input, so call with a new one and ask the User again when the answer no longer covers the plan. Steps 6 and 7 keep the DM call and the merge refusals. | `SKILL.md:437-440` |

The loop is now seven numbered steps: ask, read the answer, open the PR, record, record refusals, tell
the DM, merge refusals. The order the existing test pins (ask < open the PR < record < merge) still holds.

## Tests

Seven new tests in `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`, one per
row, all reading the section as one line:

| id | Test | Lines |
| --- | --- | --- |
| D1 | `test_should_plan_only_the_units_the_user_agreed_to_when_the_answer_refuses_one` | 135-149 |
| D2 | `test_should_ask_the_question_again_when_a_boot_finds_it_unanswered_in_the_note` | 152-166 |
| D3 | `test_should_post_the_new_read_back_when_the_plan_pr_already_exists` | 169-182 |
| D4 | `test_should_pass_the_full_forty_character_sha_when_the_po_records_the_answer` | 185-198 |
| D5 | `test_should_use_a_new_request_id_when_the_record_moves_to_a_new_head` | 201-214 |
| D6 | `test_should_hold_one_question_at_a_time_when_a_second_split_is_ready` | 217-229 |
| D7 | `test_should_name_the_record_refusals_when_the_decision_call_fails` | 232-247 |

`APPROVAL_STEPS` gains `CF104` and `request_id`, so the vocabulary is pinned in the approval section too.

## Mutations, one per row

Each mutation was applied alone to the working tree, the row's test was run, the file was restored, and
`diff -q` against the backup confirmed the restore.

| id | Mutation | Result |
| --- | --- | --- |
| D1 | delete "An answer that refuses, drops or changes a unit is not an approval of that unit." | FAILED |
| D2 | delete the Boot sentence from "When the note records a split question" to "before any other step" | FAILED |
| D3 | delete the existing-PR comment sentence from step 3 | FAILED |
| D4 | "Pass the full 40-character SHA, never the short form" → "Pass the SHA" | FAILED |
| D5 | "a new head takes a new one" → "reuse it at a new head" | FAILED |
| D6 | delete "One question at a time: while one waits, a second split's question waits too." | FAILED |
| D7 | delete step 5, the record-refusal branch | FAILED |

## Gates, at `a1d7d24`

```
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5890 passed in 364.76s (0:06:04)

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

pytest rose from 5,883 to 5,890: the seven new tests. Node stays at 36.

## Deviations

1. **D3:** the triage said "update its body". No command updates a PR body: `celestia pr open` returns
   the existing PR unchanged (`runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:70-72`),
   the catalogue has no `pr edit`, and the guard denies `gh` writes (`TC-1.10-02`). The skill posts the
   new read-back as a comment on the PR instead, with a line saying the body is the earlier attempt. This
   keeps AC 2's "or is updated" observable on the PR without inventing a capability. If the leader wants a
   real body edit, that is a product Story, not a skill sentence.
2. **D4:** the triage named `celestia pr show`; no such command exists. The skill uses `git rev-parse HEAD`
   in the PO's worktree, which returns the same commit the PR's `headRefOid` names.
3. Slot 4 of the loop is a new step 5 (record refusals), so the DM call moved from step 4 to step 6 and the
   merge refusals from step 5 to step 7. No sentence was dropped; the existing tests still pass.

## Not fixed, with reason

The triage's deferred rows, untouched:

| id | Reason |
| --- | --- |
| E3 (the look-ahead cannot keep the Labs idle-free; `CF413` has no DM branch) | Triage: a scheduling decision tied to AD-4, needs its own Story |
| E8 (a correction that changes the plan has two rules and no order) | Triage: belongs to FR-32's fix-story flow, not the split approval |
| E12 (prose tests pin document order) | Triage: accepted, because a Role skill is read top to bottom |
| L1, L2, DM `## Merge a Gold PR:242` | Triage: wording nits outside the Plan path, for the epic-close sweep |

Nothing left running. No VM run.
