# Build report — Story 8.2, round 4 fixes

**Branch**: `feat/8-2-po-asks-first`, base `81a3a61`  
**Round 4 fix commit**: `7157c04e205f4187b35a1db2a6322a6682635c6c` —
`fix(po): finish the agreed unit's record before asking again`  
**Previous head**: `201d8e7`  
**Triage**: `.ai-aftifacts/implementation-artifacts/triage-8-2-r4.md`, rows G1-G6.

Three files in the commit: `skills/factory-po/SKILL.md`, the PO skill test, and the verifier's uncommitted
edit to `tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md` (the answer now names the
units it agrees to). No production Python.

## Per id

| id | What changed | Where |
| --- | --- | --- |
| G1 | The partial-yes branch now runs the whole sequence for the agreed unit: "With a partial yes, run steps 3 to 6 for the unit the User agreed to — open its Plan PR, record the answer at its head, then ask the Delivery Manager to merge — and only then restate the question for the rest in your pane". | `SKILL.md:429-433` |
| G2 | The waiting note is `--scope story`, never `checkpoint`: "run `celestia handover write` with a `--request-id` for the note, `--scope story`, `--work-unit` and `--story-id` (the unit and its first Story), and a `text` that names the work unit and the question. Never use `checkpoint` here: that is the note the runner compacts on, so a question-only checkpoint throws your own state away." | `SKILL.md:422-426` |
| G3 | The same sentence names `--request-id` for the note. | `SKILL.md:423` |
| G4 | Boot step 7 keys the re-ask on the unit **and** the question: "look for one `decision.recorded` that names that work unit and that question, at any head". | `SKILL.md:30-32` |
| G5 | The order test anchors `opened` on step 3's real open, "then open its Plan PR as `### The Plan PR` says", which step 2's restatement does not contain. `asked < answered < opened < recorded < merged` stays. | `test_po_skill_plan_approval.py:74-81` |
| G6 | The moved-head test asserts the whole moved-head sentence and `Never reuse the old record for a new commit.`, and drops the weak `"ask the User again"` phrase. | `test_po_skill_plan_approval.py:113-124` |

One detail the triage did not name: `--scope story` requires `story_id` (`P_HANDOVER.schema.json:48-61`),
so the sentence passes `--story-id` with the unit's first Story, and `--work-unit` as well. Both are
accepted fields of `celestia handover write` (`agent_command_catalog.py`, `request_id`/`scope`/`text`
required, the two unit fields optional properties).

## Tests

| id | Test | Lines |
| --- | --- | --- |
| G1 | `test_should_open_one_plan_pr_per_work_unit_when_the_answer_agrees_to_one_unit` (partial-yes clause) | 140-164 |
| G2, G3 | `test_should_write_the_question_in_a_story_note_when_the_po_waits` (renamed from the checkpoint name) | 205-221 |
| G4 | `test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit` | 183-203 |
| G5 | the order test, above | 66-90 |
| G6 | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` | 112-137 |

The three round-3 assertions whose sentences G1-G4 replaced were rewritten to the new sentences.

## Mutations, one per pin

Each mutation was applied alone, the pinning test was run, the file was restored, and `diff -q` against
the backup confirmed the restore.

| id | Mutation | Result |
| --- | --- | --- |
| G1 | restore the round-3 partial-yes wording ("plan the unit the User agreed to, open its Plan PR, then restate the question") | FAILED |
| G2 | `--scope story` → `--scope checkpoint` | FAILED |
| G3 | drop "with a `--request-id` for the note" | FAILED |
| G4 | "names that work unit and that question" → "names that work unit" | FAILED |
| G5 | move step 3 (the real open) after the record step | FAILED |
| G6 (clause) | delete "When the PR head moves after the record … because the PR is not there." | FAILED |
| G6 (no-reuse) | "Never reuse the old record for a new commit." → "Reuse the old record at a new commit." | FAILED |

## Gates, at `7157c04`

```
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5893 passed in 365.67s (0:06:05)

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

pytest stays at 5,893: this round rewrites assertions in existing tests and adds none. Node stays at 36.

## Checked against the contract, not assumed

- `P_HANDOVER.schema.json:33-61`: `scope: story` requires `story_id`; `work_unit` is an allowed property,
  so the note can carry both. `scope: checkpoint` is described as "state saved before an active
  compaction (D23)".
- `compact_session_usecase.py:325-331`: the compactor reads `latest_checkpoint` from the same handover log,
  which is why a question-only checkpoint would be consumed as the PO's state (G2).
- `decision.recorded` carries `question` (`record_decision_usecase.py:57-59`), so keying the re-ask on the
  unit and the question text is a field the record already holds.

## Not done, with reason

| id | Reason |
| --- | --- |
| E3, E8, E12, L1, L2, DM `## Merge a Gold PR:242` | Deferred by triage 2 and unchanged by triage 4 |

Nothing left running. No VM run.
