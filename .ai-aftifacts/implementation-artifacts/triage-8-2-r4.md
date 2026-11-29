# Triage — Story 8.2, round 4

Head: `201d8e7`. Round 3 closed F1–F8. This batch is the last: two breaks and two weak pins.

## Fix

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| G1 | high | `skills/factory-po/SKILL.md:426-429` | The partial-yes branch says "open its Plan PR, then restate the question for the rest", so steps 4–7 never run for the agreed unit and its merge refuses `CF401` | The agreed unit runs the whole sequence — open the PR, record at its head, ask the DM to merge — and only then is the rest restated. Say "then" explicitly for the record and the merge request |
| G2 | high | `skills/factory-po/SKILL.md:421-423` with `:35` | `--scope checkpoint` is the D23 state note the runner compacts on (`compaction.latest_checkpoint`, `compact_session_usecase.py:153-178`). A question-only checkpoint note makes the waiting PO compact its own state away | Write the note with `--scope story` and name the unit and the question in it. Do not use `checkpoint` for this |
| G3 | medium | the Handover Note call | As written it rejects: `celestia handover write` needs a `request_id` | Add `--request-id` with the note's id |
| G4 | medium | `skills/factory-po/SKILL.md:19-22` | Keying the re-ask on the unit alone is not enough: the record also holds the `question`, and a unit can have an old answered question | Key on the unit **and** the question text, so an old answer for a different question does not suppress the ask |
| G5 | gap | `test_po_skill_plan_approval.py:76` | The `opened` anchor now matches step 2's restatement (`SKILL.md:427`), not the real open (`:430`), so swapping "open the PR" after "record" stays green | Anchor on the sentence step 3 uses for the real open, and keep `answered < opened < recorded < merged` |
| G6 | gap | `test_po_skill_plan_approval.py:120` | Asserts `"ask the User again"`, which step 5 also holds, and never asserts `"Never reuse the old record for a new commit."` (`:459-460`) | Assert both full sentences, so deleting the moved-head clause or inverting the no-reuse rule fails |

## Round rule

After this batch: gates, the six mutants, one verifier pass. If it is clean, the Story closes at its four
criteria and the residue goes to the epic-close sweep. No fifth prose round.
