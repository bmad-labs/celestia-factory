# Triage — Story 8.2, round 3

Head: `a1d7d24` on `feat/8-2-po-asks-first`. Round 2 closed D1–D7. Two of those fixes are wrong in the
way only a reader of the merge code can see, and both are mine.

## The two wrong fixes

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| F1 | high | `skills/factory-po/SKILL.md`, the unit-by-unit rule | "Plan only the units the User agreed to" keeps one Plan PR for several units, but one record covers one `work_unit` (`decision.py:66-72`), `_approve` stamps one unit (`execute_request_usecase.py:1928`) and the first squash merge closes the PR (`:727-732`). A second agreed unit then has no `approved_by:` and its Stories refuse `CF413` | One work unit, one Plan PR, one record. The question still names every unit and Story. A partial yes opens the PR for the unit the User agreed to and restates the question for the rest. Say that a unit is not planned until its own answer names it |
| F2 | high | `skills/factory-po/SKILL.md:19-22` | The Boot re-ask I asked for cannot run: it reads `--record decision`, but the record is `decisions` (`record_catalog.py:63-67`, exact lookup `record_files.py:34`), and it keys on a head that does not exist before the PR opens | Read `celestia records tail --record decisions`, key on the **work unit** alone, and have step 1 write the Handover Note (`celestia handover write --scope checkpoint`) naming the unit and the question it is waiting on |

## Smaller rows

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| F3 | medium | the Boot re-ask | "Stop before any other step" skips the interview answers and `SendMessage`, which Boot must still do | Re-ask the split question *before the split work*, after the boot reads; say so |
| F4 | medium | `celestia comment` | The command is named with none of its four required fields, so an Agent cannot run it | Name the four, or point at `celestia comment --help` and say the body is the read-back |
| F5 | medium | the refused unit | Stories the PO drafted for a refused unit have no rule | Say they are not committed and not opened in the PR; the next answer names the unit again |
| F6 | medium | the same-head retry | `CF104` on an identical retry at the same head: the second record is ignored by `approves_plan` | Say a retry of the same answer reuses the id and writes nothing new, so `CF104` means the answer changed |
| F7 | gap | `test_po_skill_plan_approval.py:74-80` | The order test asserts `asked < opened < recorded < merged`; swapping the "read the answer" step with the push still passes | Assert `asked < answered < opened < recorded < merged` |
| F8 | gap | `test_po_skill_plan_approval.py:152-166` | The Boot re-ask clause can move to the end of `## Boot` with all tests green | Index-assert it before the split work |

## Deferred — unchanged

E3 (look-ahead scheduling), E8 (correction ordering), E12 (document vs run order) and the DM wording
nits stay deferred with their reasons from `triage-8-2-r2.md`.

## Round rule

F1 and F2 decide the Story: with F1 unfixed the second unit can never merge, and with F2 unfixed the
re-ask is dead text. After this batch: gates, the mutants, and **two** lenses (Blind Hunter and
Verification Gap Finder) — the Edge Cases lens has been the source of every finding for two rounds and a
third pass would read the same document again.

If this batch leaves a high finding, the leader closes the Story at the four criteria with the residue
recorded, rather than opening a fourth prose round.
