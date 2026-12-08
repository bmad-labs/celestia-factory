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
