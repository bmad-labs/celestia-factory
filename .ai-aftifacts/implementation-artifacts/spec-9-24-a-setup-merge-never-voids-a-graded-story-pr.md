---
id: '9.24'
title: 'A Setup merge never voids a graded Story PR'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.24 A Setup merge never voids a graded Story PR

Source: `epics.md:2781-2795`. Requirements: FR-1. Spine: AD-7, AD-16 `stale-base`
(`ARCHITECTURE-SPINE.md:478`, unchanged). Proposal: `sprint-change-proposal-2026-12-08-journey-findings.md`
section 4.6 (J4), decision D5; build order section 10.3.

**Build after Story 9.26, never before.** This Story makes every feature Story wait on its unit's Setup
Stories. While N1 is open (a Setup PR that carries its Story spec, so the `main` → `staging` sync refuses
with `CF609`), one stuck Setup Story would hold every feature Story of the unit.

As the User,
I want a work unit's Setup Stories to land before its feature Stories start,
So that a Setup merge does not void the grade of an open Story PR (FR-1, AD-7, AD-16; journey 2026-12-08-01, J4).

## Story

- **J4, two rebases and one extra User answer** (`tests/uat/run/2026-12-08-01/findings.md` J4). 21:02:31 the
  merge of PR #137 at `71982bee` was refused: "`staging` moved since the grade 73df020 by README.md … the Lab
  rebases and the PR is validated, reviewed and graded again". 21:29:28 the same for PR #145 at `c3b6a288`
  (`.github/pull_request_template.md`). Evidence: `evidence/run2/run-todo-cli-2-final.jsonl`,
  `evidence/run2/dm-turns-final.jsonl` ("CF402; Lab updates the branch from staging"). `.1` graded Silver
  again at `00565bae` and needed a second User approval (issue #138).
- **The rule is right.** AD-16 (`ARCHITECTURE-SPINE.md:478`): "A move that brings a product file, such as a
  `main` → `staging` setup sync, is [`stale-base`]". `execute_request_usecase.py:2182` `_check_harmless`
  enforces it.
- **The plan is wrong.** Plan PR #136 said the setup PRs "don't block the feature Stories, which build on
  `staging`". In 2026-12-08-02 the PO chose the same on purpose (Plan PR #158,
  `tests/uat/run/2026-12-08-02/evidence/plan-pr-158.txt`): "The feature Stories do not wait on the setup
  Stories with `depends_on`: a merged setup Story stays `in-review` until the `main` → `staging` sync writes
  its `done`, and that would hold back every feature Story." The PO skill's example already puts
  `depends_on: ["checkout.setup"]` on the feature Story (`skills/factory-po/SKILL.md:339`), but no sentence
  makes it a rule.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a plan with Setup Stories in a work unit | every feature Story of that unit lists them in `depends_on`, and the Plan PR's gap list says so | `epics.md:2789-2790` |
| 2 | that plan | a feature Story's build starts only after its Setup Stories are `done` | `epics.md:2792-2793` |

## Implementation Notes

### AC 1 — the PO skill states the rule

In `skills/factory-po/SKILL.md` `### Setup Stories first` (`:290-354`), after "Order the setup Stories with
`depends_on` when one needs another" (`:314`), add one rule paragraph:

- Every `kind: feature` or `kind: fix` Story of a work unit lists every `kind: setup` Story of the same unit in
  `depends_on`. Reason in one clause: a Setup merge moves `staging` through the `main` → `staging` sync, and
  that voids the grade of every open Story PR (AD-16 `stale-base`).
- The Plan PR's gap list says "the feature Stories wait for the setup Stories" and never "do not block".
- The wait is short: the sync writes a merged Setup Story's `done` (Story 9.16), and Story 9.26 keeps that sync
  from stopping on a Ticket Tree path.

Add the rule's sentence to `STEPS` in `shared/files/repositories/test_po_skill_setup_stories.py:9-21`, so
the skill test fails while the sentence is missing.

### AC 2 — the claim already refuses

`shared/domain/rules/can_claim.py:85-90` refuses a Story whose `depends_on` entry is not `done`:
"`depends_on`: Story {open_dependency} is not `done` yet; claim this Story after its `done`". The gate is the
Story's `done`, which the `main` → `staging` sync writes, not its merge. A test pins the message for a Setup
dependency in `in-review` (the state a merged Setup Story has before the sync).

### Design decisions

1. **No plan-reader refusal.** `shared/domain/rules/plan_check.py:18` `plan_problem` refuses a whole plan on
   read. A new rule there would refuse plans already merged on a product's `staging`, so D5 keeps the rule in
   the PO skill and the Plan PR review. Enforce it in code only through a new correct-course.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/files/repositories/test_po_skill_setup_stories.py` — **first, from the run:** `test_should_name_the_setup_dependency_rule_when_the_po_reads_the_setup_section` (fails today: the Plan PR #158 text came from a skill with no such rule), then `test_should_list_the_setup_story_in_depends_on_when_the_example_is_the_plan` |
| 2 | `shared/domain/rules/test_can_claim.py` — `test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review` |

## UAT

`tests/uat/testcases/TC-9.24-01-a-setup-merge-never-voids-a-graded-story-pr.md`. NOT RUN until the build.

## Verification

Gates at `dd3fe56a`, in `AGENTS.md` section 9 order:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7229 passed in 886.29s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

AC 1 is the PO skill text. `STEPS` gained the rule tokens first, and
`test_should_name_every_setup_rule_when_the_po_reads_the_setup_section` failed while the paragraph was
missing. The rule now has one assertion per clause, so a mutant kills the clause it breaks: dropping
"of the same unit", inverting "lists every" to "may omit every", and dropping "in `depends_on`" each fail a
named assertion. The corrected `done` sentence and the absence of the old "does not write" claim are
pinned, and the gap-list sentence is pinned in `### The Plan PR`, absent from the setup section.

AC 1's ordering is a plain fact. The skill's example gains a fix Story after its setup Story, and
`test_should_read_the_plan_when_the_example_gains_a_fix_story_after_its_setup_story` answers `None` from
`plan_check`. With the fix Story moved before the setup Story the same plan answers `CF610`: "Story
checkout.fix depends on checkout.setup, which the plan lists after it; move checkout.setup before
checkout.fix".

AC 2 needs no production change. `can_claim.py:85-90` already refuses the claim.
`test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review` is green by design, so the guard was
removed in a scratch run: the test then failed with `AttributeError: 'NoneType' object has no attribute
'code'`, which proves the claim is allowed without the refusal. The block is restored and the test passes.
The refusal now names the Story's `done`, the gate the sync writes, not its merge.

`TC-9.24-01` is NOT RUN. It runs on `factory-lab`, after Story 9.26 and after the installer deploys the new
skill text.

UAT: the standalone case was not run in the batched pass; the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, verdict PASS) exercises this Story's shapes. The journey's plan listed every setup Story as a dependency of its unit's feature Stories.
