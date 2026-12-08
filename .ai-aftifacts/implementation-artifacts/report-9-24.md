# Report: Story 9.24 — A Setup merge never voids a graded Story PR

Status: implementation done, in review. UAT NOT RUN.

Worktree: `/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-work-9-24`, branch
`story/9-24-a-setup-merge-never-voids-a-graded-story-pr`. Implementation commit `f8ede72d`.

## What changed

| File | Change |
| --- | --- |
| `skills/factory-po/SKILL.md` | New rule paragraph in `### Setup Stories first`; stale `done` sentence corrected |
| `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py` | Four tokens added to `STEPS` |
| `runtime/celestia/shared/domain/rules/test_can_claim.py` | `_story` gains `kind`; new AC 2 pin test |

No production code change. `git diff` holds only the three files above and the spec. `can_claim.py`,
`plan_check.py`, `sync_staging_handler.py` and `execute_request_usecase.py` are untouched.

The rule sentence now in the skill:

> Every `kind: feature` or `kind: fix` Story of a work unit lists every `kind: setup` Story of the same unit
> in `depends_on`.

The rest of the paragraph gives the reason (a Setup merge moves `staging` through the `main` → `staging`
sync; AD-16 `stale-base`, `CF402`), the Plan PR gap-list sentence, and the short-wait facts (Story 9.16
writes `done`, Story 9.26 keeps the sync off a Ticket Tree path).

`SKILL.md:352` now reads: "The `main` → `staging` sync writes a merged setup Story's status-only `done`
(Story 9.16). Until that sync runs, a merged setup Story stays `in-review`: do not tell the User it is
done."

## Red → green

1. AC 1, skill text (plan T1 → T2). `STEPS` tokens added first.
   `pytest .../test_po_skill_setup_stories.py -k name_every_setup_rule` → **1 failed**, `assert missing == []`,
   `Left contains 4 more items`. Then the skill paragraph was added → **1 passed**.
2. AC 1, example. Passes today. Mutant: `depends_on: ["checkout.setup"]` removed from the yaml example →
   `-k example_is_the_plan` **1 failed**, `FactoryError: ... stories/1: 'depends_on' is a required property`.
   Line restored → passes.
3. AC 2, claim pin. Green by design. Mutant: the `depends_on` refusal block at `can_claim.py:85-90` replaced
   with `open_dependency = None` → `-k todo_cli_1` **1 failed**, `AttributeError: 'NoneType' object has no
   attribute 'code'` at the Assert line. Block restored, file is byte-identical to `HEAD` → passes.

## Gates at `f8ede72d`

1. `uv run --no-project --with ruff==0.17.3 ruff format --check` — `1182 files already formatted`.
2. `uv run --no-project --with ruff==0.17.3 ruff check` — `All checks passed!`.
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` —
   `7223 passed in 717.33s (0:11:57)`.
4. `node --test "installer/**/test_*.mjs"` — `tests 37`, `pass 37`, `fail 0`.

## Deviations

1. **Full suite and installer test were run** although plan T5 said not to. The build instruction required
   four gates with real counts, which is the `AGENTS.md` section 9 list. The two commands cost one run and
   change nothing.
2. **Red 2 mutant outcome differs from plan §3.** The plan predicted `stories[1].depends_on == ()`; the
   schema refuses the plan because `depends_on` is required. The conclusion is the same: the test and the
   skill example cannot drift apart.
3. **`deferred-work.md:80` still carries the closed claim.** Plan Q1 calls closing it optional, and it is
   outside this Story's three files. Named here so the Story close can decide.
4. **Spec test names.** The spec named two tests that the plan resolved to the existing `STEPS` test and the
   existing example test. No duplicate test was added, as plan Q3 decided.

## Left unverified

`TC-9.24-01` is NOT RUN. It needs `factory-lab`, Story 9.26 merged, and the installer to deploy the new
skill text into the product. Not attempted: no VM in this build.

## Round 2

Base `c2ba4d68`, head `e9814609`. Triage: `triage-9-24-r1.md`.

### X1 — the skill no longer creates an unreadable plan

The setup section now states the order: "A Story that depends on another is listed after it: `plan_check`
refuses a plan that lists a dependency later (`CF610`). A fix Story sits at the front of its unit, but after
that unit's Setup Stories." Both fix paragraphs say "after that unit's Setup Stories and before every
feature Story", and both give `depends_on` "naming that unit's Setup Stories". `` `depends_on: []` `` is
gone from the section.

`test_should_read_the_plan_when_the_example_gains_a_fix_story_after_its_setup_story` builds the skill's
example plus a fix Story after its setup Story and asks `plan_check`: `None`. The same plan with the fix
Story before the setup Story answers:

```
CF610 .ai-aftifacts/implementation-artifacts/factory-plan.yaml: Story checkout.fix depends on
checkout.setup, which the plan lists after it; move checkout.setup before checkout.fix
```

Tests pin the ordering sentence, the two fix placements, the two `depends_on` clauses, and the absence of
`` `depends_on: []` ``.

### X4 — each rule clause has its own assertion

`test_should_state_the_setup_dependency_rule_when_the_po_reads_the_setup_section` asserts the operative
clause ("lists every `kind: setup` Story"), the scope ("of the same unit"), and the field ("in
`depends_on`"), each with its own message. Mutants on a copy of the skill: dropping the scope, inverting the
verb to "may omit every", and dropping the `depends_on` phrase each kill a named assertion.

### X5 — the corrected sentence is pinned

`test_should_state_the_sync_writes_done_when_the_po_reads_the_setup_section` asserts the corrected sentence
and the absence of "does not write a merged setup Story's". Restoring the stale text kills both.

### X6 — the gap-list sentence moved

It is now in the `body` bullet of `### The Plan PR`: "When the plan holds Setup Stories, say beside the
Story list that the feature Stories wait for the setup Stories, never that the setup Stories do not block
them." Its `STEPS` token moved out of the setup section, and
`test_should_name_the_setup_wait_in_the_plan_pr_body_when_the_plan_holds_setup_stories` pins it there and
pins its absence from the setup section. The same test pins the prohibition: "never that the setup Stories
do not block them" must be present, and that phrase must appear once, so a contradicting sentence fails it.

### X7 — the refusal names `done`

`can_claim.py:89` now says "claim this Story after its `done`". The pin test asserts the exact message.

### X8 — the inverted case fails

The clause assertions above kill an inverted rule ("may omit every"), which the old token list passed. The
gap-list checker and the later-added Setup Story stay recorded in the triage, not changed.

### Other test files

The first full run caught two tests of other Stories that pinned the old fix text:
`test_po_skill_fix_stories.py` (two parameters and one test name) and `test_po_skill_user_issue.py` (one
test name and its phrase list). Both now assert the new placement and `depends_on` wording.

### Gates at `e9814609`

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7229 passed in 700.01s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

### Late review rows

Head `dd3fe56a` closes three more rows.

1. **The DM skill and the readiness notice agreed with the old rule.** `skills/factory-delivery-manager/SKILL.md`
   and `grade_readiness_usecase.py:441` said a fix Story goes at the front of the build order. Both now say:
   "Ask the PO for a fix Story at the front of its work unit, after the Setup Stories it depends on." The DM
   skill adds "and before that unit's feature Stories". The pinned test names the new phrase.
2. **A fix Story that needs a feature Story had no legal place.** Both PO fix paragraphs and the setup
   section now place it "after the Stories it depends on (setup or feature)", and before the unit's other
   feature Stories.
3. **The merged setup Story's state is now stated precisely.** The sentence reads: "Until that sync runs,
   the spec on `main` keeps its pre-build status, the Dev's `in-review` flip stays uncommitted in its
   worktree (Story 9.26), and the run stays `in-review`: do not tell the User it is done."
4. **New pins.** "Every" and "of a work unit" are asserted, and the issue Story's "and before its other
   feature Stories" is asserted. Mutants on a copy of the skill: "A" for "Every", dropping "of a work
   unit", "after" for "before", and restoring the old `in-review` sentence each kill a named assertion.

Gates at `dd3fe56a`: format `1182 files already formatted`; check `All checks passed!`; pytest
`7229 passed in 886.29s`; node `37 pass`, `0 fail`.

### Deviations

1. **A production line changed.** `can_claim.py:89` holds the X7 wording. The first round changed no
   production code; this round does, by the triage's order.
2. **Two other Stories' test files changed**, as listed above. Their subject text is the same skill section.
3. **`triage-9-24-r1.md` is not in this worktree.** It stays in the main checkout, where the leader wrote
   it; this report cites its rows.

### Still unverified

`TC-9.24-01` is NOT RUN. The fix Story path has no UAT case: the plan-level refusal is covered by the
`plan_check` test, and the journey needs a product whose readiness drops.

