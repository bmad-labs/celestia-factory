# Story 9.24 round 1: leader triage

Base: `c2ba4d68`. Reports: `review-9-24-blind-r1.md`, `review-9-24-edge-r1.md`, `review-9-24-gap-r1.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| X1 | edge H, blind H | The new rule sends a fix Story to the front of the list and gives feature/fix Stories a `depends_on` on setup Stories; `plan_check.py:61` refuses a Story listed before its dependency (`CF610`), and the two fix examples still say `depends_on: []`. The plan can become unreadable. | Say the ordering rule explicitly: a Story that depends on another is listed **after** it; a fix Story sits at the front of its unit but after its setup dependencies. Update both fix examples to list the unit's setup Stories. Tests pin the sentences. |
| X2 | edge M, blind M | The rule is unit-scoped; a setup merge still moves `staging` for open PRs in other units (AD-16 `CF402`). | **Do not change the scope.** AC 1 names the unit, and the plan-wide variant changes plan parallelism — an approval-tier change. Recorded as an open question for the User (see below); the Story keeps the approved unit scope. |
| X3 | blind M | AC 2 is a skill rule only: a feature Story that omits the dependency is still claimed. | **As approved (plan decision 1):** no plan-reader refusal. Recorded; the skill and Plan PR review enforce it. |
| X4 | gap M1/M2, blind | The rule's clauses are unpinned: deleting "lists every `kind: setup` Story of the same unit in `depends_on`" or "of the same unit" keeps the suite green. | Pin each clause with its own assertion, not a word list: the `depends_on` phrase, "every", "of the same unit". |
| X5 | gap M5 | Reverting the corrected `:359` sentence keeps the suite green. | Pin the corrected sentence and assert the stale "does not write … yet" text is absent. |
| X6 | blind M | The gap-list sentence sits outside `### The Plan PR`, where the PO reads it. | Move it into the Plan PR section, keep one sentence. Test pins its section. |
| X7 | edge M | `can_claim`'s refusal says "after its merge"; after 9.16/9.26 the gate is the Story's `done`. | Say "after its `done`". Test pins it. |
| X8 | blind low, edge low | The gap list has no checker; an inverted `STEPS` case; a setup Story added later can never be depended on. | Fix the inverted `STEPS` case (it must fail for the right clause). The others are recorded, not changed. |

## Open for the User (approval tier, recorded in `epic-9-decisions.md`)

Should the setup dependency be **plan-wide** instead of per unit? Unit scope (today) leaves a cross-unit setup
merge able to void an open Story PR (`CF402`). Plan-wide cures it and serialises every unit behind the setup work.
Not decided here; the Story implements the approved unit scope.

## After the fixes

Four gates with counts, verifier re-runs gates and mutants, then three fresh reviewers read `c2ba4d68...<new head>`.
