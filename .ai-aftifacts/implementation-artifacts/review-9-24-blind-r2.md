# Review: Story 9.24 — blind hunter, round 2

Range: `c2ba4d68...4349932f` (Story base `37b5ebaf`). Read at `4349932f` in
`$TMPDIR/celestia-review-blind-9-24-r2`. Own copy. No VM. No `tests/uat/` review. No planning edit.

Verdict: **FAIL**. 1 high, 4 medium, 3 low.

Round 2 changed the PO skill, three test files, the spec and the report. One production line changed:
`can_claim.py:89`. The four probes from the brief answer `None` (a readable plan): the skill example with a
fix after its setup; a unit with two setup Stories and a fix; a fix in a later unit that depends on an
earlier unit's setup Story; a feature Story whose `depends_on` order differs from the list.

No finding re-opens X2 (unit scope) or X3 (no plan-reader refusal): both are approved, and E9-6 records the
open question outside this branch (`6d63f744`).

## Findings

### High

**H1. The Delivery Manager still asks for the fix Story at the front of the build order, which undoes the
new PO placement.**
`skills/factory-delivery-manager/SKILL.md:393`

> 2. Ask for one `kind: fix` Story at the front of the build order, before any planned Story. The PO

The same ask sits in the readiness notice at
`runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py:441`:

> `f"merged at {drop_sha[:7]}. Ask the PO for a fix Story at the front of the build order."`

`runtime/celestia/shared/files/repositories/test_delivery_manager_skill_readiness.py:33` pins the stale
phrase with `"at the front of the build order",`. Story 5.9's AC says the same
(`.ai-aftifacts/planning-artifacts/epics.md:1807`). The PO skill now says the opposite at
`skills/factory-po/SKILL.md:370`:

> 1. Write one Story with `kind: fix`. Put it after that unit's Setup Stories and before every feature Story

Measured: a plan that follows the DM ask (fix first) and the PO rule (fix `depends_on` its Setup Story)
answers `CF610`: "Story checkout.fix depends on checkout.setup, which the plan lists after it; move
checkout.setup before checkout.fix". If the PO obeys the DM and drops the dependency, the setup merge voids
the fix PR's grade — the defect this Story removes. The trigger path is a readiness drop, so this is not an
edge.

Fix: change the DM skill to "after that unit's Setup Stories and before its feature Stories"; change the
notice string the same way; change the pinned phrase. The epics AC says "at the front of the build order";
the correct-course, or the recorded reading "front of its unit, after the Setup Stories", must cover it.

### Medium

**M1. The fix placement and "any other Story it needs first" cannot both hold when that Story is a feature
Story of the same unit.**
`skills/factory-po/SKILL.md:370`

> 1. Write one Story with `kind: fix`. Put it after that unit's Setup Stories and before every feature Story

`skills/factory-po/SKILL.md:372`:

> 2. Give it `depends_on` naming that unit's Setup Stories, plus any other Story it needs first, and `touches`

`skills/factory-po/SKILL.md:353`:

> A Story that depends on another is listed after it: `plan_check` refuses a plan that lists a dependency

Measured: `checkout.fix` depends on `("checkout.setup", "checkout.1")` and is listed before `checkout.1`;
`plan_check` answers `CF610`: "Story checkout.fix depends on checkout.1, which the plan lists after it; move
checkout.1 before checkout.fix". The skill says the fix is before every feature Story and after any Story
it needs first. A fix that needs a feature Story of its own unit is unsatisfiable.

Fix: "Put it after that unit's Setup Stories and after any Story it needs first, before the unit's
remaining feature Stories." Add a `plan_check` test where a fix Story depends on a same-unit feature Story.

**M2. The rule's subject "Every … Story of a work unit" has no assertion; the suite accepts a rule that
binds only one Story.**
`runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:121-125`

> assert "lists every `kind: setup` Story" in stated, (
>     "the rule must say the Story lists its unit's setup Stories"
> )
> assert "of the same unit" in stated, "the rule must scope the dependency to one work unit"
> assert "in `depends_on`" in stated, "the rule must name the field that holds the dependency"

Measured mutants of `skills/factory-po/SKILL.md:347`:

- `Every `kind: feature` or `kind: fix` Story` → `A `kind: feature` or `kind: fix` Story`: 31 tests pass.
- `Story of a work unit` → `Story`: 11 tests pass.

AC 1 says **every** feature Story of the unit lists the Setup Stories. A future edit can make the rule
optional for some Stories and every gate stays green. X4 asked for each clause to have its own assertion;
the subject clause is still missing.

Fix: assert the full subject: `"Every `kind: feature` or `kind: fix` Story of a work unit" in stated`.

**M3. The user-issue fix placement's "before its feature Stories" is unpinned.**
`skills/factory-po/SKILL.md:390`

> unit's Setup Stories and before its feature Stories, and title it `fix: <issue title> (#<n>)`, with the

`runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:151-153` counts only the two
"after that unit's Setup Stories" and "naming that unit's Setup Stories" phrases:

> assert stated.count("after that unit's Setup Stories") == 2
> assert stated.count("naming that unit's Setup Stories") == 2
> assert "`depends_on: []`" not in stated

Measured mutant: change `:390` to "after its feature Stories"; 31 tests pass. The user-issue fix would then
run after the unit's feature Stories, not next. The report says the two fix placements are pinned; only the
first half of the second one is.

Fix: assert "after that unit's Setup Stories and before its feature Stories" or count "before its feature
Stories" == 1.

**M4. The `in-review` half of the corrected sync sentence is still false, and X5's pin does not touch it.**
`skills/factory-po/SKILL.md:361-362`

> The `main` → `staging` sync writes a merged setup Story's status-only `done` (Story 9.16). Until that sync
> runs, a merged setup Story stays `in-review`: do not tell the User it is done.

`skills/factory-dev/SKILL.md:90-91`:

> 3. For a `kind: setup` Story, leave the spec's `in-review` flip **uncommitted**: the runner reads the status
>    from the worktree, and the PR carries product files only, never a Ticket Tree file (AD-23).

The sync reads the spec on the merge worktree and writes `done`
(`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:469-489`); its fixture seeds
`status: ready-for-dev` (`test_sync_staging_handler.py:1368`). So `main`/`staging` holds the spec's
pre-build status, not `in-review`; only the last `run.build-result` says `in-review`. The PO that reads the
plan or the spec sees `ready-for-dev`/`draft`. X5's pin at
`runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:128-134` asserts the true first
sentence and the absence of the old negative; it neither asserts nor corrects "stays `in-review`". The
round-1 B4 defect is still present, and the fix is incomplete.

Fix: "Until that sync runs, the spec still holds its pre-build status and no `done` commit exists; the last
`run.build-result` says `in-review`: do not tell the User it is done." Update the pin and
`spec-9-24-a-setup-merge-never-voids-a-graded-story-pr.md:73`.

### Low

**L1. The Plan PR gap-list sentence still has no scope for the in-unit Plan PR.**
`skills/factory-po/SKILL.md:429-431`

> question names every work unit, its `path` and where `bmad-spec` comes from, and every Story. When the
> plan holds Setup Stories, say beside the Story list that the feature Stories wait for the setup Stories,
> never that the setup Stories do not block them.

But `skills/factory-po/SKILL.md:424` says:

> `user_words` must match the answer; a PR inside an approved unit has no record and reports its Story.

A fix Story's Plan PR is inside an approved unit. It has no record and no gap list. The sentence asks for a
Story-list sentence in a body that reports one Story. X6 moved the sentence into `### The Plan PR` but did
not add the scope that round-1 B8 named.

Fix: "When the PR carries a split or a new unit and the plan holds Setup Stories, …". Pin the scope.

**L2. The fix-Story test docstring still says the fix goes at the front of the build order.**
`runtime/celestia/shared/files/repositories/test_po_skill_fix_stories.py:1`

> """Story 5.9: the PO puts a `kind: fix` Story at the front of the build order (FR-32).

The same file now asserts "after that unit's Setup Stories" and "before every feature Story". The docstring
teaches the old placement.

Fix: "Story 5.9: the PO puts a `kind: fix` Story at the front of its unit, after the Setup Stories (FR-32)."

**L3. One new test name breaks the project naming rule.**
`runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:138`

> def test_should_state_that_a_dependency_is_listed_after_the_story_that_needs_it():

AGENTS.md section 9 requires `test_should_<expected_outcome>_when_<condition>`. This name has no `_when_`.

Fix: `test_should_list_a_dependency_first_when_a_story_needs_it`.

## Verification

1. `pytest runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py
   runtime/celestia/shared/files/repositories/test_po_skill_fix_stories.py
   runtime/celestia/shared/files/repositories/test_po_skill_user_issue.py
   runtime/celestia/shared/domain/rules/test_can_claim.py -q` — `83 passed in 0.30s`.
2. Probe 1 (skill example + fix after setup), probe 2 (two setups + fix), probe 3 (later unit fix on
   earlier setup), probe 4 (`depends_on` order differs): `None` for each.
3. DM ask + PO setup dependency: `CF610` "Story checkout.fix depends on checkout.setup, which the plan lists
   after it; move checkout.setup before checkout.fix".
4. Fix needs a same-unit feature first: `CF610` "Story checkout.fix depends on checkout.1, which the plan
   lists after it; move checkout.1 before checkout.fix".
5. Mutants on `skills/factory-po/SKILL.md`, each restored byte for byte (sha256 equal to `HEAD`):
   `Every` → `A` (31 passed), drop `of a work unit` (11 passed), `before its feature Stories` → `after its
   feature Stories` (31 passed).
6. Read, not run: `sync_staging_handler._write_setup_done` and `_done_on`, `factory-dev/SKILL.md:84-95`,
   `test_sync_staging_handler.py:1368`, `epic-9-decisions.md` (E9-1…E9-5 at `4349932f`; E9-6 lands at
   `6d63f744`, outside the Story branch).

Left unverified: the four full-repo gates at `e9814609` (report counts), `TC-9.24-01`, and any host or VM
behaviour.
