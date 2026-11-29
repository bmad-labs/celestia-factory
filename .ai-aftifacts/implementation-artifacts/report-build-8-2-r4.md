# Build report — Story 8.2, round 3 fixes

**Branch**: `feat/8-2-po-asks-first`, base `81a3a61`  
**Round 3 fix commit**: `201d8e744e53d0b33712712bbeea11fe1e9f8108` — `fix(po): one unit, one plan PR, one record`  
**Previous head**: `a1d7d24`  
**Triage**: `.ai-aftifacts/implementation-artifacts/triage-8-2-r3.md`, rows F1-F8.

Two files changed: `skills/factory-po/SKILL.md` and
`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`. No production Python.

## Per id

| id | What changed | Where |
| --- | --- | --- |
| F1 | Step 2 now states the unit rule: "One work unit, one Plan PR, one record: a unit is not planned until the answer names it, and each unit's PR is opened and merged on its own." A partial yes plans the agreed unit, opens its PR, then restates the question for the rest. Step 3 opens "its Plan PR" for "that unit". `### The Plan PR` gives the reason: one record covers one unit, the merge stamps `approved_by:` on that unit, and the merge closes the PR, so the next unit takes its own. | `SKILL.md:375-377`, `:424-430` |
| F2 | Boot step 7 reads `celestia records tail --record decisions --n 20` (plural, the catalog name) and looks for one `decision.recorded` that names that work unit "at any head" — no head key. Step 1 now writes the question before waiting: `celestia handover write --scope checkpoint` with `text` naming the work unit and the question. | `SKILL.md:30-32`, `:421-423` |
| F3 | The re-ask is Boot step 7, after the six boot reads, and says the split work waits for the answer. It no longer says "stop before any other step", so the interview answers and `SendMessage` still run. | `SKILL.md:30-32` |
| F4 | Step 3 names the four required fields of `celestia comment`: `request_id`, `target: pr`, `number` (the PR) and `text` (the new read-back), and says the `text` states that the body is from the earlier attempt. | `SKILL.md:432-435` |
| F5 | Step 2: a unit the answer refused "is not committed and does not enter any PR, and the next answer must name it again before it is planned". | `SKILL.md:427-429` |
| F6 | Step 4: "A retry of the same answer at the same head reuses that `request_id` and writes nothing new." Step 5 now reads `CF104` as "the answer changed". | `SKILL.md:443`, `:446` |
| F7 | The order test takes a fifth anchor, `answered = approval.index("Read the answer against the question")`, and asserts `asked < answered < opened < recorded < merged`; `opened` now names step 3's "open its Plan PR". | `test_po_skill_plan_approval.py:74-81` |
| F8 | The Boot test index-asserts the re-ask after "Answer your interview questions" inside `## Boot`, and before `## Plan` in the file. | `test_po_skill_plan_approval.py:175-195` |

The loop keeps seven steps; only steps 1-4 changed. `APPROVAL_STEPS` is unchanged and still satisfied.

## Tests

| id | Test | Lines |
| --- | --- | --- |
| F1 | `test_should_open_one_plan_pr_per_work_unit_when_the_answer_agrees_to_one_unit` | 136-156 |
| F5 | `test_should_leave_the_refused_units_stories_out_of_the_plan_when_the_answer_refuses_a_unit` | 159-172 |
| F2, F3, F8 | `test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit` | 175-195 |
| F2 | `test_should_write_the_question_in_a_checkpoint_note_when_the_po_waits` | 197-210 |
| F4 | `test_should_name_the_comment_fields_when_the_plan_pr_already_exists` | 213-227 |
| F6 | `test_should_reuse_the_request_id_when_the_same_answer_is_retried_at_the_same_head` | 230-241 |
| F7 | the order test, above | 66-91 |

The three round-2 tests whose sentences this round replaced (`plan only the units the User agreed to`,
`--record decision`, the comment wording) were rewritten to the new sentences rather than left to fail.

## Mutations, one per changed sentence

Each mutation was applied alone, the pinning test was run, the file was restored, and `diff -q` against
the backup confirmed the restore.

| id | Mutation | Result |
| --- | --- | --- |
| F1 (loop) | replace "One work unit, one Plan PR, one record … merged on its own." with "Plan the units the answer names." | FAILED |
| F1 (plan PR) | delete "A Plan PR holds one work unit … takes its own PR." | FAILED |
| F2 | `--record decisions` → `--record decision` | FAILED |
| F2 (note) | delete the `celestia handover write --scope checkpoint` sentence from step 1 | FAILED |
| F3 / F8 (after the reads) | move the re-ask step above "Answer your interview questions" | FAILED |
| F8 (before the split) | move the re-ask step out of `## Boot` into `## Plan` | FAILED |
| F4 | replace the four `celestia comment` fields with "and state that the body is from the earlier attempt" | FAILED |
| F5 | replace the refused-unit rule with "the refused units are planned later" | FAILED |
| F6 | "reuses that `request_id` and writes nothing new" → "writes a second record" | FAILED |
| F7 | move step 2 (read the answer) after step 3 (open the PR) | FAILED |

## Gates, at `201d8e7`

```
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5893 passed in 350.49s (0:05:50)

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

pytest rose from 5,890 to 5,893: three new tests; three round-2 tests were rewritten in place. Node stays
at 36.

## Checked against the contract, not assumed

- Record name: `record_catalog.py:60-63` holds `"name": "decisions"`, so the plural `--record decisions`
  is the name the tail call accepts.
- One record, one unit: `decision.py:66-72` matches `pr`, `sha` and `work_unit`; `_approve`
  (`execute_request_usecase.py:1923-1931`) writes `approved_by:` for the one named unit; the merge closes
  the PR. Hence one unit per Plan PR.
- `celestia handover write` requires `request_id`, `scope`, `text`; a `checkpoint` scope needs no
  `work_unit`, so the unit and the question travel in the `text`.
- `celestia comment` requires `request_id`, `target`, `number`, `text` — the four fields F4 names.

## Not done, with reason

| id | Reason |
| --- | --- |
| E3 (look-ahead scheduling) | Deferred by triage, unchanged |
| E8 (correction ordering) | Deferred by triage, unchanged |
| E12 (document vs run order) | Deferred by triage, unchanged |
| L1, L2, DM `## Merge a Gold PR:242` | Deferred by triage, unchanged |

Nothing left running. No VM run.
