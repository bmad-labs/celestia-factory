# Review (edge cases): Story 9.24 — r1

**Lens:** forgotten corner cases. **Commit read:** `c2ba4d68` (feature `f8ede72d`, docs `c2ba4d68`), base
`37b5ebaf`. **Date:** 2026-12-09. **Verdict:** FAIL — 1 high, 4 medium, 1 low.

Scope: ACs `epics.md:2789-2793`, `spec-9-24-a-setup-merge-never-voids-a-graded-story-pr.md`,
`plan-9-24.md`, `report-9-24.md`, J4 (`tests/uat/run/2026-12-08-01/findings.md:56-67`).

Environment: own detached worktree at `$TMPDIR/celestia-review-edge-9-24/repo`. No VM. No product edit. No
process left running. Probes at `$TMPDIR/celestia-review-edge-9-24/probes/`.

## Evidence runs

| Command | Result |
| --- | --- |
| `pytest test_po_skill_setup_stories.py test_can_claim.py` at `c2ba4d68` | 57 passed |
| `pytest probes/test_edge_9_24.py` | 7 passed (each assertion is the finding's input) |
| `pytest probes/test_repo_edge_9_24.py` | 3 passed; prints the `CF610` message below |

The probes import the real `plan_check`, `can_claim` and `YamlPlanRepository`. The refusals below are the
program's output, not a reading of the text.

## Findings

### F1 — HIGH — A fix Story at the front, obeying the new rule, refuses the whole plan (`CF610`)

**Where:** `skills/factory-po/SKILL.md:368-369` (and `:387-388` for an issue fix) against
`skills/factory-po/SKILL.md:347`; refused at `runtime/celestia/shared/domain/rules/plan_check.py:61` and
raised at `runtime/celestia/shared/files/repositories/yaml_plan_repository.py:88-90`.

The new rule at `:347` says every `kind: fix` Story lists its unit's Setup Stories. The Fix Stories section
still says (`:368-369`):

> Put it at the front of the `stories` list, before every planned Story, so the Factory works on it next.

The unit's Setup Stories are at the same front (`:305-306`). `plan_check` refuses any Story that depends on a
Story the plan lists after it. So the two instructions cannot both be obeyed.

**Input** (quick reproduction, real repository):

```
stories: [1-2 fix depends_on ["1-1"], 1-1 setup, 1-3 feature depends_on ["1-1"]]
```

**Failure:** the plan does not read.

```
.ai-aftifacts/implementation-artifacts/factory-plan.yaml: Story 1-2 depends on 1-1, which the plan lists
after it; move 1-1 before 1-2        (CF610)
```

The refusal is not local to the fix Story. `YamlPlanRepository.stories()` raises for every caller
(`yaml_plan_repository.py:88`), so the Delivery Manager cannot claim any Story of the plan, and a Plan PR
that carries the plan is refused on the plan-change path (`execute_request_usecase.py:881-883`). Reachable
on the first readiness drop of any product whose plan holds Setup Stories —
that is the routine path this section exists for. The escape (place the fix after the Setup Stories) works
and is not what the text says.

**Test:** none. `test_po_skill_setup_stories.py:33` checks tokens only; no test parses a plan that holds a
fix Story and a Setup Story. Probe:
`probes/test_repo_edge_9_24.py::test_should_refuse_the_plan_when_a_fix_story_at_the_front_lists_the_setup_story`.

**Fix:** `:368-369` → "Put it after that unit's Setup Stories and before every feature Story of the unit, so
the Factory works on it next." `:387-388` → "in the current work unit, after that unit's Setup Stories and
before its feature Stories". Add a plan-check test with a fix Story, a Setup Story and a feature Story.

### F2 — MEDIUM — The same section still says `depends_on: []`, so a fix Story skips the wait

**Where:** `skills/factory-po/SKILL.md:370` and `:390`.

> Give it `depends_on: []` unless the fix needs another Story first

**Input:** a unit with Setup Story `1-1` in `in-review`; fix Story `1-2` with `depends_on: []`, at the front.
**Failure:** the plan reads and the claim is allowed (probe:
`test_should_prove_fix_with_empty_depends_on_starts_before_setup_done`). The fix Story builds, its PR is
graded, and the Setup sync then moves `staging` → `CF402` → rebase, re-validate, re-review, re-grade. That
is J4 through the fix path, the one path AC 1 named with "or `kind: fix`". The two sentences (`:347` and
`:370`) contradict each other on the same page.

**Test:** none.

**Fix:** `:370` and `:390` → "Give it `depends_on` naming that unit's Setup Stories, as the rule above says,
plus any other Story it needs first."

### F3 — MEDIUM — The rule is unit-scoped, the harm is plan-scoped

**Where:** `skills/factory-po/SKILL.md:347` ("of the same unit") and `:349` ("every open Story PR of that
unit").

`_check_harmless` (`execute_request_usecase.py:2182-2203`) compares a PR's base with `origin/staging`. A
Setup merge moves `staging` for every open Story PR, of any unit. J4's own evidence says "every open Story
PR's grade is void" (`findings.md:63-64`); the skill narrows it to one unit. The Delivery Manager may run
two Labs, one per unit (`factory-delivery-manager/SKILL.md:90`, `:107`).

**Input:** Lab 1 holds an open PR of `2-3`; Lab 2 merges a Setup PR of `3-1`. **Failure:** the `2-3` grade
holds a base that `staging` left; the next merge refuses `CF402`. No plan can hold the wait: `plan_check.py:61`
refuses any Story that depends on a Story the plan lists after it, so a unit-2 Story cannot depend on a
unit-3 Setup Story. AC 1's `depends_on` mechanism cannot express this case at all.

**Test:** none. Probe `test_should_prove_cross_unit_setup_dependency_is_optional_and_accepted` shows the
cross-unit dependency is legal but not required, and that an unrelated unit-2 Story claims while a unit-1
Setup Story is `in-review`.

**Fix:** state the merge rule with the wait: "A Setup PR merges only while no Story PR is open, of any unit."
Correct `:349` "of that unit" → "of any unit". Add the two-Lab case to the UAT case.

### F4 — MEDIUM — Plans merged before this rule get no refusal and no detector

**Where:** `runtime/celestia/shared/domain/rules/plan_check.py:18-65` (no `setup` mention; `grep -c setup`
= 0) and `skills/factory-po/SKILL.md:347` (present tense, no retroactive step).

D5 keeps the rule out of `plan_problem`, so an old plan still reads. That is a decision, not a defect. The
defect is the second half: nothing names the old plan as stale.

**Input:** a plan merged before 9.24; feature `2-3` with `depends_on: ()`, Setup Story `2-1` in `in-review`.
**Failure:** `plan_problem` answers None and the claim answers None (probe
`test_should_prove_old_plan_claims_feature_while_setup_is_in_review`). AC 2 — "a feature Story's build
starts only after its Setup Stories are `done`" — is false for that plan, and stays false until a person
re-plans the unit. Every product on `staging` today holds such a plan. A re-plan can add the dependency
(`plan_change.py:102-114` reports it as a health problem, it does not refuse), but no text asks for it.

**Test:** none.

**Fix:** one sentence in the Setup section: "A plan merged before this rule keeps its old order. Add the
dependency to each feature Story of a unit whose Setup Story is not `done`, on that unit's next re-plan."
Optionally a `plan:setup-wait` health problem for a feature Story whose unit holds an open Setup Story.

### F5 — MEDIUM — A Setup Story stuck `in-review` freezes the unit, and the refusal names the wrong remedy

**Where:** `runtime/celestia/shared/domain/rules/can_claim.py:85-90`;
`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:289-312` (a plan or history read
fault logs and writes no `done`), `:469-476` (0 or 2 spec paths: logs and writes no `done`);
`skills/factory-delivery-manager/SKILL.md` (no `depends_on` branch; the only `CF413` branches are `:164`
`lab_loop`, `:194`/`:290`/`:307` `review_cycle`, `:482` `parked`).

**Input:** the User merges a Setup PR; the sync then writes no `done` for it (history read fault, or the
merged tree holds no single spec). The Setup Story stays `in-review`. **Failure:** every feature claim of
the unit answers `CF413` with "Story 1-1 is not `done` yet; claim this Story after its merge" — a merge the
User already made. The Delivery Manager has no written step for a `depends_on` refusal, so it cannot tell a
short sync wait from a permanent write failure. The only visible signal is the Release report's open-Setup
list (`factory-delivery-manager/SKILL.md:406`), which the DM reads much later.

The refusal itself is correct and pinned (`test_can_claim.py:188`). The remedy text and the DM procedure are
not.

**Test:** the refusal: `test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review`. The stuck state
and the remedy: none.

**Fix:** `can_claim.py:89` → "Story {id} is not `done` yet; the `main` → `staging` sync writes its `done`,
then claim this Story". Add one DM line beside the `lab_loop` branch: "A `CF413` that names `depends_on` is
a wait for the sync; claim another ready Story and re-read the plan". Add a health problem when a merged
Setup Story holds no `done` after one sync.

### F6 — LOW — "The Plan PR's gap list" is the Blueprint-gap list, and no check reads it

**Where:** `skills/factory-po/SKILL.md:350` against `:425` and `:575`.

`:425` defines the Plan PR body as "the question first ... then the gaps you found as one list". `:575`
scopes a gap to a Blueprint part: "A gap blocks only the Stories that need that part of the Blueprint." The
new sentence puts a scheduling fact in that list.

**Input:** a plan with Setup Stories and a PO that found no Blueprint gap. **Failure:** the wait sentence is
absent, or the User reads it as a Blueprint gap that blocks Stories. AC 1's second half ("the Plan PR's gap
list says so") has no test and no reader: `TC-9.24-01` is NOT RUN (`report-9-24.md`, "Left unverified").

**Test:** none.

**Fix:** `:350` → "The Plan PR body names the wait beside the Story list: 'the feature Stories wait for the
setup Stories', never 'the setup Stories do not block the feature Stories'." Keep "gaps" for Blueprint gaps.

## Hunt list — handled

| Input | Where handled | Test |
| --- | --- | --- |
| Setup Story `in-review`, feature depends on it, claim | `can_claim.py:85-90` refuses; the detail names the Setup Story | `test_can_claim.py:188` (new) |
| `depends_on` cycle: Setup → feature → Setup, or self | `plan_check.py:57` calls `_cycle` (`:93-119`); the message names the walk | `test_plan_check.py:77,82` |
| Setup depends on Setup | `plan_check` order + `can_claim` generic dependency check; probe: refused while the first is `in-review`, allowed when `done` | covered by `test_can_claim.py:177` |
| `depends_on` names a Story the plan does not hold | `plan_check.py:52-56`; `can_claim.py:85` refuses too if the plan read is bypassed | probe `test_should_prove_missing_dependency_and_done_setup` |
| Setup `done` | claim allowed | probe, same test |
| A unit with Setup Stories and no feature Story | no rule applies; the plan reads | probe (`setup-only plan: None`) |
| A feature Story lists a Setup Story of another unit | legal: `storyId` accepts any plan id (`_common.schema.json`), the order rule is met | probe `test_should_prove_cross_unit_...` |
| The skill example: one Setup Story, one feature Story with `depends_on: ["checkout.setup"]` | `SKILL.md:339`; the rule and the example agree | `test_po_skill_setup_stories.py:55` |
| Duplicate `depends_on` entry | schema `uniqueItems: true` | `test_schemas.py` |

The example is consistent with the new rule. It cannot expose F1 and F2, because it holds no fix Story and
no second unit.

## Smell check (12 guide words)

| Smell | Verdict |
| --- | --- |
| Duplicated Code | **Yes — cause of F1/F2.** `SKILL.md:368-370` and `:387-391` state the fix placement and `depends_on: []` twice. One copy would have been reconciled. Fix both with F1/F2. |
| Shotgun Surgery | No: one file plus one test file. |
| Feature Envy | No. |
| Data Clumps | No. |
| Long Method | No. |
| Divergent Change | No. |
| Large Class | No. |
| Long Parameter List | Pre-existing: `can_claim` takes 9 arguments (`can_claim.py:57-67`). Not from this diff. |
| Primitive Obsession | Pre-existing: `kind` is a bare string across `Story`, rules and tests. Not from this diff. |
| Message Chains | No. |
| Dead Code | No. |
| Speculative Generality | No: no production code was added. |

## Counts

| Severity | Count |
| --- | --- |
| High | 1 (F1) |
| Medium | 4 (F2, F3, F4, F5) |
| Low | 1 (F6) |

Highest-value fix: F1 and F2, in one edit of the two fix-Story paragraphs.
