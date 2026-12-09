# Review: Story 9.24 — blind hunter, round 1

Range: `37b5ebaf...c2ba4d68` (`f8ede72d` feat, `c2ba4d68` docs). Read at `c2ba4d68` in a clone at
`$TMPDIR/celestia-review-blind-9-24/work`. Own copy. No VM, no `tests/uat/` review, no planning edit.

Verdict: **FAIL**. 2 high, 7 medium, 6 low.

What the change is: one rule paragraph and one truth fix in `skills/factory-po/SKILL.md`, four `STEPS`
tokens, one claim test, and the record. No production code change.

## Findings

### High

**B1. The rule scopes to one work unit, so every unit after the first is still exposed.**
`skills/factory-po/SKILL.md:347`

> Every `kind: feature` or `kind: fix` Story of a work unit lists every `kind: setup` Story of the same unit in

But a Setup Story is plan-wide: `skills/factory-po/SKILL.md:305-306` says "Plan one `kind: setup` Story for
each failed check ... at the front of the `stories` list, before any feature Story", and
`skills/factory-po/SKILL.md:399` says "A Plan PR holds one work unit: one record covers one unit ... so the
next unit takes its own PR." So the Setup Stories belong to the first unit only. A second unit's feature
Stories have no Setup Story "of the same unit", so they list nothing, and a free Lab claims them while the
first unit's Setup Stories are still `in-review` (`can_claim.py:85` reads `depends_on` only). The next
`main` → `staging` sync then voids those grades — the defect of journey J4.

Fix: scope to the plan, not the unit:
`Every kind: feature or kind: fix Story lists every kind: setup Story that the plan lists before it in depends_on.`
`plan_check.py:54-66` already requires a `depends_on` entry to be listed earlier, and the Setup Stories are
at the front, so the wider sentence is implementable. AC 1's "of that unit" then needs a
`bmad-correct-course` clause; the skill sentence must not wait for it.

**B2. The new rule contradicts the "Fix Stories first" section, on the very kind the rule widens to.**
`skills/factory-po/SKILL.md:370`

> 2. Give it `depends_on: []` unless the fix needs another Story first, and `touches` globs that name the

Same at `skills/factory-po/SKILL.md:390`. And `skills/factory-po/SKILL.md:368-369` says "Put it at the front
of the `stories` list, before every planned Story". So a fix Story of a unit with an open Setup Story must
list a Setup Story that is listed after it: `plan_check.py:61` refuses that plan —
"Story {id} depends on {late}, which the plan lists after it" (`CF610`). A fix Story in another unit is not
covered by B1's rule at all, so it builds before the Setup Stories merge and pays the voided grade.

Fix: state one order that both sentences can hold, for example: put the fix Story after the unit's Setup
Stories and before its feature Stories, with `depends_on` naming every Setup Story it needs. Then correct
`depends_on: []` in both places to "unless a Story it needs, or a Setup Story of its unit, is still open".

### Medium

**B3. AC 2 is text only; a plan that omits the dependency claims at once.**
`runtime/celestia/shared/domain/rules/can_claim.py:85`

> open_dependency = next((needed for needed in story.depends_on if _status(plan.get(needed)) != DONE), None)

Measured: a feature Story with `depends_on=()` in a unit with a `ready-for-dev` Setup Story answers
`None` (claim allowed); the same Story with the dependency answers `CF413`. So no code path enforces the
rule: not `can_claim`, not `plan_check` (no setup rule, `plan_check.py:18-66`), not another skill (grep:
only `factory-po` writes the plan), not the plan reader (`release_report.py:21` only reports open setups).
D5 accepts this for the MVP. Then AC 2 must be read as a text claim, and the skill should say what a
forgotten dependency costs: one rebase, one re-grade, one second Silver ask. The current paragraph states
the rule as a fact without that caveat.

Fix: one sentence after the rule: "Nothing refuses a plan that omits this; the Plan PR review is the only
gate." Or add a `plan_problem` warning after the migration that D5 defers.

**B4. The corrected `:352` sentence names a state the branch does not hold.**
`skills/factory-po/SKILL.md:359-360`

> The `main` → `staging` sync writes a merged setup Story's status-only `done` (Story 9.16). Until that sync
> runs, a merged setup Story stays `in-review`: do not tell the User it is done.

The sync half is true: `sync_staging_handler.py:239` calls `_write_setup_done`, and its test seeds the spec
`status: ready-for-dev` and expects `done`. The `in-review` half is false for the branch. Story 9.26's rule
keeps the setup Story's flip uncommitted (`skills/factory-dev/SKILL.md:90`: "leave the spec's `in-review`
flip **uncommitted**"), so `main` holds the pre-build status (`draft` for a new Story) until the sync. Only
the last `run.build-result` record says `in-review`. A PO that greps the spec reads `draft`, not `in-review`.

Fix: "Until that sync runs, the spec still holds its pre-build status and no `done` commit exists: do not
tell the User it is done." Also correct `spec-9-24-...md:90` ("the state a merged Setup Story has before the
sync").

**B5. `STEPS` is a word check; an inverted rule passes it.**
`runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:9-25`

> "`kind: feature` or `kind: fix`",

Measured: I replaced the rule with its opposite —
"may omit every `kind: setup` Story of the same unit from `depends_on`" — kept every token, and all five
tests in the file passed. The test binds substrings, not the rule. Deleting the whole first sentence does
fail the test (the token goes), so the red proof in the report is real but weak: the test cannot tell
"lists" from "may omit".

Fix: assert the rule sentence whole, as `PER_FAILED_CHECK` already does for the other sentence:
`assert "lists every `kind: setup` Story of the same unit in `depends_on`" in stated`. Keep the four tokens
for their prose only.

**B6. The new claim test pins the generic `depends_on` refusal, not the Setup rule.**
`runtime/celestia/shared/domain/rules/test_can_claim.py:188-202`

> def test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review():

`can_claim` never reads `kind` (grep: no `kind` in `can_claim.py`), so `kind="setup"` changes nothing. The
body repeats `test_should_refuse_cf413_naming_the_dependency_when_it_is_not_done`
(`test_can_claim.py:177-185`), message included. The report's red proof mutated the generic
`open_dependency` block, so it proves the CF413 guard, not AC 2. A green pin that cannot fail for the rule
it names is a false signal.

Fix: delete it (the existing CF413 test already holds the guard) or make it prove the rule end to end: build
the plan from `plan_example("### Setup Stories first")` and assert the claim of the feature Story answers
`CF413`, then clear the Setup Story's status and assert `None`. That is a test of the example plus the rule.

**B7. "of that unit" understates the blast radius of the sync.**
`skills/factory-po/SKILL.md:348-349`

> grade of every open Story PR of that unit (AD-16 `stale-base`, `CF402`), so the Lab rebases and grades

The sync moves `staging` for every unit. AD-16 (`ARCHITECTURE-SPINE.md:478`) makes any product-file move
`stale-base` for every open Story PR, not only the unit's. A PO that reads this concludes another unit's
open PRs are safe. This is the same defect as B1, stated as a fact.

Fix: "voids the grade of every open Story PR, whichever unit".

**B8. The gap-list sentence has no home in the Plan PR contract.**
`skills/factory-po/SKILL.md:350-351`

> again. The Plan PR's gap list says "the feature Stories wait for the setup Stories", never "the setup

`### The Plan PR` (`skills/factory-po/SKILL.md:422-425`) defines the body as "the question first, under
`**The question**`, then the gaps you found as one list". A gap is a missing Blueprint part; the setup wait
is an ordering fact, and an in-unit Plan PR (a fix Story) "has no record and reports its Story"
(`skills/factory-po/SKILL.md:421`), so it has no gap list at all. The rule therefore asks for text in a place
the PR contract does not name, and cannot apply to the Plan PR that adds a fix Story.

Fix: add the sentence to `### The Plan PR` under the `body` bullet, and scope it: "the Plan PR that adds a
work unit". No contradiction with AD-16 or Story 9.26: both describe the merge and the sync, not the body.

**B9. A Setup Story added later can never be depended on, and nothing refuses it.**
`skills/factory-po/SKILL.md:347`

> Every `kind: feature` or `kind: fix` Story of a work unit lists every `kind: setup` Story of the same unit in

A later Plan PR that adds a Setup Story (a readiness check fails again) appends it. Every feature Story of
the unit is already earlier in the list, so `plan_check.py:60-66` refuses the `depends_on` entry they would
now need. Nothing refuses the plan that leaves them unchanged, so the new Setup Story merges with open
feature PRs of its unit.

Fix: one clause: "A Plan PR that adds a Setup Story to a unit adds it before that unit's open feature and
fix Stories, and adds it to their `depends_on` in the same PR."

### Low

**B10. The claim test uses a plan the plan reader refuses.**
`runtime/celestia/shared/domain/rules/test_can_claim.py:190-191`

> setup = _story("todo-cli.setup", kind="setup", status="in-review")

`_story` defaults `unit=UNIT` = `epic-4` (`test_can_claim.py:33`, `:26`). `plan_check.py:38-45` refuses a
quick-flow id in a project unit, so `epic-4` with `todo-cli.setup` is a plan that would answer `CF610`.
The fixture cannot be a real plan.

Fix: pass `unit="spec-todo-cli"` to both Stories, or use project ids (`9-1`, `9-2`).

**B11. The example does not show the rule.**
`skills/factory-po/SKILL.md:315`

> name the files it changes. This example puts one setup Story before one feature Story:

One Setup Story and one feature Story shows an ordering, not "every ... lists every". No fix Story appears,
although the rule covers `kind: fix`. A PO that copies the shape for a plan with two Setup Stories cannot
see that both must be listed.

Fix: add a second Setup Story (`depends_on: ["checkout.setup"]`) and list both in `checkout.1`, or add one
sentence after the fence that names the two-item case.

**B12. `STEPS` now requires Story numbers as skill text.**
`runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:23-24`

> "Story 9.16",
> "Story 9.26",

These pin citations, not rules. A renumbering, or the correct-course that AC 1 needs for B1, fails the test
for a citation. The section already had to be corrected once because Story 9.16 landed (B4).

Fix: drop the two tokens, or assert them in the sentence test that B5 adds, where the citation has a context.

**B13. "The wait is short" ignores the refusal path.**
`skills/factory-po/SKILL.md:351-352`

> Stories do not block the feature Stories". The wait is short: the sync writes a merged setup Story's

A product-file conflict refuses the sync (`sync_staging_handler.py:217-226`) before `_write_setup_done`
(`:239`), so no `done` is written and every dependent Story waits for the User's hand merge. Plan risk 1
admits it; the skill does not.

Fix: "the wait is one sync when the merge is clean; a product-file conflict opens one Escalation and the
unit waits for the User."

**B14. Two claims in the record are not exact.**
`.ai-aftifacts/implementation-artifacts/report-9-24.md:16`

> No production code change. `git diff` holds only the three files above and the spec.

The range holds five files: the three above, the spec, and this report. Also, the red proof for AC 2
(`report-9-24.md`, "Red → green" item 3) mutates the generic `depends_on` guard, so it does not isolate the
Setup rule (B6). The report should say the pin covers the CF413 guard as it applies to a Setup dependency,
not AC 2's rule.

Fix: name all five files; state the mutant's scope.

**B15. The deferred register still carries the closed claim.**
`.ai-aftifacts/implementation-artifacts/deferred-work.md:80-81`

> summary: The `main` → `staging` sync does not write a merged setup Story's status-only `done` commit, although AD-6 and AD-7 say it does.

Story 9.16 shipped the write (`sync_staging_handler.py:239`, `:289`), and this Story corrects the same claim
in the skill (B4). The register is the latest state, so an open item that a later Story closed is a defect
in the register.

Fix: close the entry, citing Story 9.16 and this Story's `SKILL.md:359`.

## Direct answers

| Question | Answer |
| --- | --- |
| Does the rule leave a hole? | Yes. B1 (another unit's Setup Stories), B2 (a fix Story at the front of the list), B9 (a Setup Story added later). A unit with no Setup Story is fine. |
| Does the gap-list sentence contradict AD-16 or 9.26? | No. It contradicts `### The Plan PR` (`SKILL.md:422-425`) and cannot apply to an in-unit Plan PR: B8. |
| Is the corrected `:352` sentence true today? | Half. The sync does write `done` (`sync_staging_handler.py:239`). "Stays `in-review`" is false for the branch: B4. |
| Does the skill example match the rule? | For one Setup Story, yes (`SKILL.md:339`). For "every", no: B11. |
| Is there a code path that starts a feature Story first? | Yes. `can_claim.py:85` reads `depends_on` only; `plan_check` has no setup rule; no other skill writes the plan: B3. |
| Does the `STEPS` test fail for the rule? | No. It fails for words; an inverted rule with the same tokens passes: B5. |

## Verification

Clone: `$TMPDIR/celestia-review-blind-9-24/work`, at `c2ba4d68`.

1. `pytest runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py runtime/celestia/shared/domain/rules/test_can_claim.py -q` — `57 passed in 0.19s`.
2. Inverted rule with all tokens kept, then the same file — `5 passed in 0.09s` (B5). Reverted.
3. `$TMPDIR/celestia-review-blind-9-24/hole_test.py` — feature Story with `depends_on=()` → `None`; with the dependency → `CF413` (B3).
4. Read, not run: `sync_staging_handler.py`, `done_commit.py`, `plan_check.py`, `plan_pr_only.py`, `release_report.py`, `story_spec.py`, `skills/factory-dev/SKILL.md:90`, `skills/factory-delivery-manager/SKILL.md:268`.

Left unverified: the four repo gates at `f8ede72d` (the report's counts), `TC-9.24-01`, and any host or VM
behaviour.
