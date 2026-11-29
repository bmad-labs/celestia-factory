# Triage — Story 8.2, round 1

Head: `6fcce09` on `feat/8-2-po-asks-first`, base `81a3a61`.
Sources: `report-verify-8-2.md`, `review-blind-hunter-8-2-r1.md`,
`review-edge-cases-8-2-r1.md`, `review-verification-gap-8-2-r1.md`.

The Story is prose and tests, so every finding is a sentence an Agent will follow or a test that cannot
fail. Four reviewers converged on two clusters: **surviving text that still orders the approval after the
PR**, and **the moved-head code mapped to the wrong path**.

## Cluster A — text that still puts the PR first

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| A1 | high | `skills/factory-po/SKILL.md:448` | "and one Plan PR whose read-back the User approves" — the look-ahead orders read-back approval after the PR, the D3 path, two sentences after the section says the PR opens after the answer | "one Plan PR, opened after the User answers, whose read-back the User has already read" |
| A2 | high | `skills/factory-po/SKILL.md:379`, `:421` | Both still say the User approves the read-back or the head, which is the pre-fix model | Say the User answers in the pane first, and the read-back is what the record's `user_words` must match |
| A3 | high | `skills/factory-po/SKILL.md:370` | "Open this PR only after the User answered the split question" is unconditional, but the fix-story and sync paths open an inside-unit Plan PR with no split answer (AD-16 step 2, FR-32) | Scope it: the **first** Plan PR of a court waits for the split answer; a later inside-unit Plan PR follows the same ask-then-open order with its own question, and a fix-story PR opens on the Story's own approval. Cite AD-16 `:457-464` |
| A4 | medium | `skills/factory-po/SKILL.md:430` | A second record at the same head is written after the first, and `approves_plan` ignores it | One record per head: if a record already exists for that `pr` and `sha`, do not write another |

## Cluster B — which code at which path

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| B1 | high | `skills/factory-po/SKILL.md` step 4, `skills/factory-delivery-manager/SKILL.md:314-317`, `:329` | The DM is told to ask with the **recorded** sha. `_check_pr` (`execute_request_usecase.py:1850-1855`) runs before `_approval` (`:1857-1868`), so that path answers `CF101`, not `CF401`. `CF401` appears only when the request names the **current** head | Step 4 and the DM text must say: read the head first, record at that head, and ask to merge at that same head. The DM's refusal list gains `CF101` = your `sha` is stale, read the head again; `CF401` = no record at this head, ask the User again; `CF402` = `staging` moved |
| B2 | medium | `test_delivery_manager_skill_plan.py:81` | The test expects a **prefix** of the old sentence, so restoring `"or the head moved"` keeps 15/15 green | Assert the whole sentence and `assert "or the head moved" not in plan`, as the PO test does at `:113` |

## Cluster C — tests that cannot fail

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| C1 | medium | `test_po_skill_plan_approval.py` | Deleting the `### The Plan PR` precondition (edit 2 of 4) leaves 1,070 tests green | Pin it: the section must say the PR opens after the answer |
| C2 | medium | same | `## Plan`'s "before any Plan PR" reversed to "after" still passes | Pin the direction, not the phrase |
| C3 | medium | same | Criterion 2's "And" sentence and criterion 3's "and stop" are unpinned | One assert each |
| C4 | low | `tests/uat/testcases/TC-8.2-03` | The case asks at the new head, which is `CF401`'s path, while the skill tells the DM to ask at the recorded one | The case already proves the criterion; add `TC-8.2-04` only if the DM path needs it — otherwise say in the case that it asks at the head the record does not cover |

## Accepted now, not fixed

The verifier fixed two case defects in place (`TC-8.2-03` precondition, `TC-8.2-01` open-PR check); the
builder must not revert them.

## Round rule

No high or medium open in the changed files. B1 and A3 are the two that decide whether the Story can
close: a DM told to ask with the wrong sha sees `CF101` and the skill's sentence is then false.
