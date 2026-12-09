# Review (edge cases): Story 9.24 — r2

**Lens:** forgotten corner cases in the round 2 fixes. **Commit read:** `4349932f`. **Round 2 change:**
`e9814609..4349932f` over base `c2ba4d68`. **Date:** 2026-12-09. **Verdict:** FAIL — 0 high, 2 medium,
1 low.

Scope: `triage-9-24-r1.md`, ACs `epics.md:2789-2793`,
`spec-9-24-a-setup-merge-never-voids-a-graded-story-pr.md`, `report-9-24.md` `## Round 2`,
`skills/factory-po/SKILL.md`, `plan_check.py`, `can_claim.py`.

Environment: own detached worktree at `$TMPDIR/celestia-review-edge-9-24-r2/repo`, read at `4349932f`.
No VM. No product edit. No process left running. Probes at `$TMPDIR/celestia-review-edge-9-24-r2/`.

## Evidence runs

| Command | Result |
| --- | --- |
| `pytest` the five changed test files at `4349932f` | 99 passed |
| `probe.py` — the six hunt inputs against real `plan_check` and `can_claim` | output below |
| `probe2.py`, `probe3.py` — fix depends on a feature Story; two setups; old plan | output below |
| Mutation: delete "and before its feature Stories" from `SKILL.md:390` | 31 passed (the suite does not see it) |

The probes import the real rules. Every refusal below is program output.

## Findings

### E1 — MEDIUM — the Delivery Manager and the readiness notice still send the fix to the front

**Where:** `skills/factory-delivery-manager/SKILL.md:393`,
`runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py:441`, pinned by
`runtime/celestia/shared/files/repositories/test_delivery_manager_skill_readiness.py:33`.

`grade_readiness_usecase.py:441` writes every readiness-drop notice:

> Ask the PO for a fix Story at the front of the build order.

`SKILL.md:393` tells the Delivery Manager what to ask:

> Ask for one `kind: fix` Story at the front of the build order, before any planned Story.

The round 2 PO rule says the opposite: a fix Story sits **after** its unit's Setup Stories
(`skills/factory-po/SKILL.md:354,370`), because the Setup Story is a planned Story.

**Input:** a readiness drop on a unit that holds Setup Story `checkout.setup`. The DM follows its skill and
asks for the fix at the front. The PO writes `checkout.fix` before `checkout.setup`, with the
`depends_on: ["checkout.setup"]` that the rule also demands.

**Failure:** the whole plan does not read:

```
CF610 ... Story checkout.fix depends on checkout.setup, which the plan lists after it; move
checkout.setup before checkout.fix
```

`YamlPlanRepository.stories()` raises for every caller (`yaml_plan_repository.py:88`), so no Story of the
plan can be claimed. This is the r1 F1 failure, one hop back: the PO skill is fixed, the ask that triggers
the write is not.

**Test:** `test_delivery_manager_skill_readiness.py:33` pins the stale phrase "at the front of the build
order". No test checks the DM ask or the notice against the PO rule.

**Fix:** `SKILL.md:393` → "Ask for one `kind: fix` Story after that unit's Setup Stories and before its
feature Stories." `grade_readiness_usecase.py:441` → "Ask the PO for a fix Story after the unit's Setup
Stories." Change the test token to "after that unit's Setup Stories", and assert "before any planned
Story" is absent.

### E2 — LOW — a fix Story that depends on a feature Story has no legal placement

**Where:** `skills/factory-po/SKILL.md:370-372` (readiness fix) and `:389-392` (User-issue fix).

Step 2 says the fix takes "plus any other Story it needs first". Step 1 says put the fix "before every
feature Story of the unit". A same-unit feature Story in that dependency makes the two sentences
incompatible.

**Input:** unit `spec-checkout` holds `checkout.setup` (setup), `checkout.other` (feature),
`checkout.fix` (fix, `depends_on: ["checkout.setup", "checkout.other"]`), and the fix is listed before
`checkout.other`, as step 1 says.

**Failure:** `plan_check` refuses the whole plan:

```
Story checkout.fix depends on checkout.other, which the plan lists after it; move checkout.other
before checkout.fix
```

Move the fix after `checkout.other` and the plan reads, but step 1 is broken and nothing refuses it. The
fix runs after a feature Story, so it is not "next". The dependency forces that wait, so the placement
sentence is the wrong half.

**Test:** none. `test_yaml_plan_repository.py:36-46` already holds a `kind: fix` Story after a feature
Story; no test puts one in a unit with Setup Stories.

**Fix:** "before every feature Story it does not depend on" in both places. Add a `plan_check` case with a
fix Story that depends on a feature Story.

### E3 — LOW — the user-issue placement is not pinned, and the report's claim is false

**Where:** `skills/factory-po/SKILL.md:389-390`;
`runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:146-162`;
`runtime/celestia/shared/files/repositories/test_po_skill_fix_stories.py:64-72`.

`report-9-24.md` `## Round 2` says: "Tests pin the ordering sentence, the two fix placements, the two
`depends_on` clauses". The placement test counts only "after that unit's Setup Stories". "before every
feature Story" is asserted from the readiness paragraph alone. The User-issue paragraph's "before its
feature Stories" has no assertion.

**Input:** delete "and before its feature Stories" from `SKILL.md:390`.

**Failure:** 31 tests pass. A User-issue fix can be planned after the feature Stories, so it no longer
runs next. The report's "two fix placements" claim is false for that half.

**Test:** none. The mutation above is the proof.

**Fix:** assert "before its feature Stories"; or write the User-issue sentence as "before every feature
Story of the unit" so the existing assertion covers both.

## Hunt list

| Input | Result | Test |
| --- | --- | --- |
| Fix Story with two setup dependencies, one listed after it | **Handled.** `CF610`: "Story checkout.fix depends on checkout.setup2, which the plan lists after it; move checkout.setup2 before checkout.fix". The PO moves the setup Story. | `test_plan_check.py:87` (one dependency, same rule) |
| A unit whose Setup Story is listed last | **Handled when the rule is obeyed.** A feature that lists it is refused `CF610` with the move. An old plan with no dependency reads. | `test_plan_check.py:87` |
| `depends_on` names a Story in another unit | **Handled.** Legal, and pinned: `reset.1` of `spec-reset` depends on `1-2` of `epic-1` and the plan reads. Listed after it, the order rule refuses it. | `test_plan_check.py:37-44` |
| A cycle | **Handled.** "dependency cycle checkout.setup -> checkout.fix -> checkout.setup". | `test_plan_check.py:77,82,107` |
| AC 2: Setup Story `in-review`, feature claims | **Handled.** `CF413`: "`depends_on`: Story todo-cli.setup is not `done` yet; claim this Story after its `done`". Code and test agree. | `test_can_claim.py:188` |
| Old plans | **Handled as decided (D5).** Nothing refuses them; the probe answers `None` for a plan with a Setup Story last and no `depends_on`. The claim is allowed, so AC 2 is false for that plan until a re-plan. | none; probe |

## Smell check (12 guide words)

| Smell | Verdict |
| --- | --- |
| Duplicated Code | **Yes — cause of E1.** The fix placement lives in the PO skill, the DM skill and the notice text. One copy drifted. |
| Divergent Change | **Yes — same cause.** The routine readiness path edits one statement of the placement rule, not all three. |
| Shotgun Surgery | No: the round 2 diff touches one skill plus its tests. |
| Feature Envy | No. |
| Data Clumps | No. |
| Long Method | No. |
| Large Class | No. |
| Long Parameter List | Pre-existing: `can_claim` takes 9 arguments. Not from this diff. |
| Primitive Obsession | Pre-existing: `kind` is a bare string. Not from this diff. |
| Message Chains | No. |
| Dead Code | No. |
| Speculative Generality | No. |
