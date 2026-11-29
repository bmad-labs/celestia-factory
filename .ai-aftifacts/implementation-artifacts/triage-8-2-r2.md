# Triage — Story 8.2, round 2

Head: `c4e3c2f` on `feat/8-2-po-asks-first`. Triage 1 (`triage-8-2-r1.md`) is closed: A1–A4, B1–B2,
C1–C4 are fixed and each pin was mutated.

This file routes what triage 1 did not: the Edge Cases Hunter read the skill as an Agent's run-time
instruction and found corners the first pass left out. Each row below traces to one of the four
acceptance criteria or to "the skill must not tell an Agent something false".

## Fix now

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| D1 | high | `skills/factory-po/SKILL.md:407-409` | The gate is "until the User answers", not "until the User agrees", so a "no", a "wait" or a partial answer ("epic-9 yes, epic-10 wrong") passes and step 2 opens the PR. AC 2 makes the User's answer the thing that lets the plan merge | Read the answer against the question, unit by unit. Open the PR only for the units the User agreed to; restate the rest in the pane and wait again. State: an answer that refuses or changes a unit is not an approval of that unit |
| D2 | high | `skills/factory-po/SKILL.md:409-410` | A restart mid-question leaves the question only in the pane; `Repeat the question in your Handover Note` is written but Boot does not read it back | Say plainly: on every boot, if a Handover Note records an unanswered split question, ask it again before anything else |
| D3 | medium-high | `skills/factory-po/SKILL.md:411-412` | Criterion 2 says the PR "opens, or is updated"; the skill only opens. An existing PR keeps its old body and the head moves under a stale body | When the PR already exists, update its body to the new read-back too, then record at the new head |
| D4 | medium | `skills/factory-po/SKILL.md` step 4 | A short SHA in the record, or in the DM's request, answers `CF101` (`_check_pr`), which the text now maps to a stale sha — but nothing tells the PO to use the full 40 characters | Say the full 40-character SHA, as `celestia pr show` prints it |
| D5 | medium | `skills/factory-po/SKILL.md` step 4 | A second record at a new head with the same request id answers `CF104` (`REQUEST_ID_REUSED`, `set_contacts` style guard on decisions) | One new request id per head |
| D6 | medium | `skills/factory-po/SKILL.md` | Two splits in one court can leave two open questions; the skill never says one at a time | One open question at a time; a second split waits for the answer to the first |
| D7 | medium | `skills/factory-po/SKILL.md:414-418` | "record the User's answer" assumes a question was asked, and has no failure branch | Say what to do when `celestia decision record` refuses (`CF101`, `CF104`): read the head again, use a new request id, ask again if the answer no longer covers the plan |

Each fix gets a test in `test_po_skill_plan_approval.py` that fails when the sentence is removed or
reversed.

## Deferred — with the reason

| id | Finding | Reason |
| --- | --- | --- |
| E3 | The look-ahead cannot keep the Labs busy, and nothing covers the miss | A scheduling decision about the look-ahead's own loop, tied to AD-4's daily review, not to FR-40's ask-before-PR. It needs a Story of its own; the sentence that claimed it is corrected by A1, which is enough for this AC |
| E8 | A correction that changes the plan has two rules and no order | The correction path belongs to FR-32's fix-story flow, not to the split approval. Naming an order here would invent a second procedure |
| E12 | The prose tests pin document order, not run order | True and accepted: a Role skill is a document an Agent reads top to bottom, and the order of the steps is the only order it can follow. The verifier proved a swapped step pair fails |
| L1, L2, `## Merge a Gold PR:242` | Wording nits in the DM skill outside the Plan path | Outside this Story's two sentences in that file; recorded for the epic-close sweep |

## Round rule

No high or medium open in `skills/factory-po/SKILL.md` or the two skill tests. After this batch the
verifier re-runs the gates and the mutants, and three fresh reviewers read the result once more: this is
prose, and round 1 proved prose needs a second reader.
