# Plan: Story 9.24 — A Setup merge never voids a graded Story PR

**Approved by the build leader, 2026-12-09.** Checks pass against `epics.md:2781-2795`, AD-7, AD-16 (unchanged),
D5. Leader decisions: Q1 fix the false `:352` sentence now; Q2 the gap-list sentence in the setup section only;
Q3 `STEPS` only (no duplicate named test); Q4 cover `kind: fix` too; Q5 build after 9.26 (it is); Q6 cross-unit
setup dependencies out of scope.

Baseline: spec `spec-9-24-a-setup-merge-never-voids-a-graded-story-pr.md` at `c3955cc1`. Code and skill read
at `c3955cc1` (`git show`). Story branch: `feat/epic-9-reliability`. Build after Story 9.26 (`epics.md:2795`).

Goal: the PO skill makes every feature or fix Story wait on its unit's Setup Stories in `depends_on`, and the
Plan PR says so. No production code changes. `can_claim` already refuses the claim.

Success: the STEPS test is red before the skill edit and green after; the AC 2 pin test fails under a removed
`depends_on` guard and passes with it; ruff format, ruff check and the two targeted test files pass.

## 1. Drift check

| Claim in the spec | Evidence at `c3955cc1` | Verdict |
| --- | --- | --- |
| `shared/domain/rules/can_claim.py:85-90` refuses an open `depends_on` | `can_claim.py:85` `open_dependency = next((needed for needed in story.depends_on if _status(plan.get(needed)) != DONE), None)`, refusal at `:87-90` with the exact message the pin test asserts | Holds |
| `execute_request_usecase.py:2182` `_check_harmless` enforces `stale-base` | `:2182` `def _check_harmless(self, base: str, remedy: Remedy, ticket_tree: bool = False) -> None:`, raises `ErrorCode.STALE_BASE` at `:2203` | Holds |
| Spine AD-16 quotes the `main` → `staging` sync as `stale-base` | `ARCHITECTURE-SPINE.md:478` "A move that brings a product file, such as a `main` → `staging` setup sync, is." | Holds |
| `plan_check.py:18` `plan_problem` refuses a whole plan on read | `plan_check.py:18` `def plan_problem(...)`; it has no setup rule and none is added here | Holds; D5 keeps it so |
| The example already puts `depends_on: ["checkout.setup"]` on the feature Story | `skills/factory-po/SKILL.md:339` | Holds; the example is not the gap |
| The rule has no sentence in the skill | `### Setup Stories first` (`:290-354`) holds `:314` "Order the setup Stories with `depends_on` when one needs another", and no sentence about feature Stories | Holds; this is the gap |
| "The wait is short: the sync writes a merged Setup Story's `done` (Story 9.16)" | Story 9.16 is built: `sync_staging_handler.py:222-224` "a Setup Story merged to `main` gets its status-only `done` in this same sync", `_write_setup_done` at `:261`, run moves to `merged` at `:360`; `spec-9-16` `## Verification` records the live run writing `done` | Holds; see next row |
| **Drift 1.** `SKILL.md:352-353` "The `main` → `staging` sync does not write a merged setup Story's status-only `done` commit yet. Until it does, a merged setup Story stays `in-review`: do not tell the User it is done." | False after Story 9.16. `deferred-work.md:80` still carries the same closed claim | **Drift.** Correct it in T3; otherwise the new rule contradicts the line below it |
| AC 1 says "every feature Story"; the spec's Implementation Notes say "every `kind: feature` or `kind: fix` Story" | `epics.md:2790` names feature only. A fix Story PR pays the same `CF402` | **Wording gap, not a conflict.** Follow the spec and the User's instruction: "feature or fix". Recorded in Q5 |
| Spec's AC-to-test table names `test_should_name_the_setup_dependency_rule_when_the_po_reads_the_setup_section` | No such test exists. `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section` (`:29`) is the same check driven by `STEPS` | **Name drift.** The existing test is the pin; T1 makes it red. No duplicate test (Q4) |
| Spec's second named test `test_should_list_the_setup_story_in_depends_on_when_the_example_is_the_plan` | Exists as `test_should_plan_the_setup_story_before_the_feature_story_when_the_example_is_the_plan` (`:51`), asserting `stories[1].depends_on == ("checkout.setup",)` at `:66` | Holds under another name; no change |

No other drift: `plan_check.py`, `factory-plan.schema.json`, `_common.schema.json:32-35` (`storyId` accepts
any plan id, so a setup id is legal in `depends_on`), and the spine are unchanged by this Story.

## 2. Tasks

Five tasks. Each one names the file, the anchor and the exact text. Order matters: T1 goes red before T2.

### T1 — Add the rule's tokens to `STEPS` (the red test)

File: `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py`, `STEPS` at `:9-21`.

Add four entries after `"`main` → `staging` sync"` at `:20`:

```python
    "`kind: feature` or `kind: fix`",
    "the feature Stories wait for the setup Stories",
    "Story 9.16",
    "Story 9.26",
```

The list then ends:

```python
    "`main` → `staging` sync",
    "`kind: feature` or `kind: fix`",
    "the feature Stories wait for the setup Stories",
    "Story 9.16",
    "Story 9.26",
]
```

Each token must sit on one line in the skill, because the test compares raw text, newlines included.

### T2 — Add the rule paragraph to the PO skill

File: `skills/factory-po/SKILL.md`. Insert after the closing fence of the plan example at `:345` and before
"A setup Story's PR targets `main`, never `staging`." at `:347`. Keep the example's colon sentence ("This
example puts one setup Story before one feature Story:") next to its fence.

Exact paragraph (six lines, no heading, so `section()` still ends at `### Fix Stories first`):

```markdown
Every `kind: feature` or `kind: fix` Story of a work unit lists every `kind: setup` Story of the same unit in
`depends_on`. A Setup merge moves `staging` through the `main` → `staging` sync, and that move voids the
grade of every open Story PR of that unit (AD-16 `stale-base`, `CF402`), so the Lab rebases and grades
again. The Plan PR's gap list says "the feature Stories wait for the setup Stories", never "the setup
Stories do not block the feature Stories". The wait is short: the sync writes a merged setup Story's
status-only `done` (Story 9.16), and Story 9.26 keeps that sync from stopping on a Ticket Tree path.
```

### T3 — Correct the stale paragraph at `:352-353`

File: `skills/factory-po/SKILL.md`. Replace this text:

```markdown
The `main` → `staging` sync does not write a merged setup Story's status-only `done` commit yet. Until it
does, a merged setup Story stays `in-review`: do not tell the User it is done.
```

with:

```markdown
The `main` → `staging` sync writes a merged setup Story's status-only `done` (Story 9.16). Until that sync
runs, a merged setup Story stays `in-review`: do not tell the User it is done.
```

Reason: Story 9.16 shipped the write (`sync_staging_handler.py:222-224`). The old text is false and it
contradicts T2's "wait is short" clause. The token "`main` → `staging` sync" stays present, so `STEPS` keeps
passing. This task is outside AC 1's literal words; it is one sentence in the file this Story edits. See Q1.

### T4 — Pin AC 2 in `test_can_claim.py`

File: `runtime/celestia/shared/domain/rules/test_can_claim.py`.

First, `_story` needs a `kind` parameter, because the setup Story is the one in `in-review`. Replace the
signature at `:30` (one line, 107 characters today; adding `kind` crosses the 110 limit) with:

```python
def _story(
    story_id="4-2",
    *,
    unit=UNIT,
    depends_on=(),
    touches=("src/story/**",),
    status="ready-for-dev",
    kind="feature",
):
```

and pass it in the constructor at `:35`: `kind=kind,`.

Then add this test after `test_should_refuse_cf413_naming_the_dependency_when_it_is_not_done` (`:169-177`):

```python
def test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review():
    # Arrange
    setup = _story("todo-cli.setup", kind="setup", status="in-review")
    feature = _story("todo-cli.1", depends_on=("todo-cli.setup",))
    plan = (setup, feature)
    expected = (
        STORY_NOT_READY,
        "`depends_on`: Story todo-cli.setup is not `done` yet; claim this Story after its merge",
    )

    # Act
    refusal = _claim(stories=plan, story=feature)

    # Assert
    assert (refusal.code, refusal.detail) == expected
```

`in-review` is the state a merged setup Story holds until the sync writes `done`. No production code changes:
`can_claim.py` stays as it is.

### T5 — Run the gates

1. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py runtime/celestia/shared/domain/rules/test_can_claim.py -q`
2. `uv run --no-project --with ruff==0.17.3 ruff format --check runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py runtime/celestia/shared/domain/rules/test_can_claim.py`
3. `uv run --no-project --with ruff==0.17.3 ruff check runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py runtime/celestia/shared/domain/rules/test_can_claim.py`

Do not run the full suite (leader rule). Do not run the installer test: it copies `skills/` and asserts no
skill content (`installer/test_install.mjs:73-110`). Markdown is not linted.

## 3. First failing tests and the red proof

### Red 1 (AC 1) — `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section`

Do T1 only, then run T5 command 1 narrowed with `-k name_every_setup_rule`:

```
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 \
  pytest runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py \
  -k name_every_setup_rule -q
```

Expected red: `assert missing == []` fails, and `missing` holds exactly:

```
['`kind: feature` or `kind: fix`',
 'the feature Stories wait for the setup Stories',
 'Story 9.16',
 'Story 9.26']
```

Do T2, run the same command: PASS. This proves the test binds the skill text, not the test file.

### Red 2 (AC 1, example) — `test_should_plan_the_setup_story_before_the_feature_story_when_the_example_is_the_plan`

Passes today. Mutant proof: delete `depends_on: ["checkout.setup"]` from the skill's yaml example
(`SKILL.md:339`), run `-k example_is_the_plan`. Expected red at `:66`
`assert stories[1].depends_on == ("checkout.setup",)` → `()`. Restore the line. This shows the example and
the rule cannot drift apart.

### Red 3 (AC 2) — `test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review`

The pin test is green on the first run, because the refusal already ships. Prove it can fail: in
`can_claim.py:85-90`, replace the body with `open_dependency = None` (or comment the block). Run
`-k todo_cli_1`. Expected red: `AttributeError: 'NoneType' object has no attribute 'code'` at the Assert
line, so the claim is allowed when the setup Story is `in-review`. Restore the block, run again: PASS. Ship
no change to `can_claim.py`.

If the reviewer wants the message half pinned separately, mutate only the message text (for example
`after its merge` → `after merge`): the pin test goes red. That half is also held by the existing
`test_should_refuse_cf413_naming_the_dependency_when_it_is_not_done`.

## 4. Contract check

| Contract | Expected after the build | How to check |
| --- | --- | --- |
| No production code change | `runtime/celestia/shared/domain/rules/can_claim.py`, `plan_check.py`, `sync_staging_handler.py`, `execute_request_usecase.py` untouched | `git diff --stat` holds only the three files below |
| Files changed | `skills/factory-po/SKILL.md`, `test_po_skill_setup_stories.py`, `test_can_claim.py` | same |
| No plan-reader refusal (D5) | `plan_check.py` and `factory-plan.schema.json` unchanged; a plan that ignores the rule still reads, merges and claims | diff is clean; the rule lives in the skill and the Plan PR review |
| No design edit | no change under `designs/`, `ARCHITECTURE-SPINE.md`, PRD, `epics.md`, `intent/` | `git status` on those paths is clean |
| Spec untouched | `spec-9-24-...md` keeps `status: 'ready-for-dev'` until the build sets its own status | diff is clean |
| No schema change | `depends_on` already accepts any `storyId` (`_common.schema.json:32-35`), setup ids included | schema diff is clean |
| Skill stays one source | `skills/factory-po/SKILL.md`; the installer copies `skills/` (`installer/install.mjs:16`) | no second copy edited |
| Skill section intact | the paragraph has no heading, so `section("### Setup Stories first")` still ends at `### Fix Stories first` | T5 command 1 |
| UAT | `TC-9.24-01` is NOT RUN in this plan; it runs on `factory-lab` after 9.26 | spec `## Verification` stays NOT RUN |

## 5. Risks

1. **One setup Story holds the whole unit.** The rule makes every feature or fix Story of the unit wait for
   every setup Story. A setup Story that parks or fails blocks the unit. Mitigation: Story 9.16 writes `done`
   at the next sync, Story 9.26 keeps that sync from stopping on a Ticket Tree path, and a failure opens an
   Escalation. Residual: the unit waits for the User's answer. Accept: the alternative is one rebase, one
   re-review and one re-grade per open Story PR, plus a second Silver approval (journey J4, issue #138).
2. **No code gate.** A PO plan that ignores the skill still merges and still pays `CF402` (D5 keeps
   `plan_check` out). Accepted for the MVP; a later correct-course can add the check when an existing plan
   can be migrated.
3. **Deployed copies lag.** A product keeps the old skill text until the installer runs again. The UAT
   precondition already greps `$PRODUCT_ROOT/.claude/skills/factory-po/SKILL.md` (TC-9.24-01 preconditions).
4. **T3 is outside AC 1's words.** It is a one-sentence truth fix so the section does not contradict itself.
   If the reviewer refuses it, T2's last sentence must go, and the rule loses its "the wait is short" answer.
   Not recommended (Q1).
5. **The fix-kind widening.** AC 1 says "feature"; the rule covers `kind: fix` too. A fix Story pays the same
   `CF402`. Accepted; recorded in Q5.
6. **The dependency is by unit, not by file.** A unit whose feature Stories do not need the setup Story's
   files still waits. Setup Stories are small (one PR each), and `touches` overlap is what `can_claim` reads
   next, so the cost is one merge and one sync. Accepted.

## 6. Open questions

| # | Question | Recommendation |
| --- | --- | --- |
| Q1 | Correct `SKILL.md:352-353` now, or leave it to a later Story? | **Correct now (T3).** Story 9.16 made the text false, and T2 cites that same sync. Two opposite sentences in one section is a defect. One sentence, same file, same section. Also close `deferred-work.md:80` at Story close (implementation artifact, optional). |
| Q2 | Does AC 1's "gap list" sentence belong in `### Setup Stories first` or in the Plan PR body rules at `:418`? | **Setup section only.** `:418` describes Blueprint gaps. AC 1 names the gap list as the place the plan states the setup wait, and the setup section is what the PO reads when it plans setup Stories. |
| Q3 | Add the dedicated test the spec names, or extend `STEPS`? | **Extend `STEPS` only (T1).** The existing test is the same check and goes red on the new tokens. A second test would assert the same paragraph twice. If the reviewer wants the whole sentence pinned, add the named test and drop two tokens, so one fact has one source. |
| Q4 | Should the rule cover `kind: fix` when AC 1 says "feature"? | **Cover both**, as the spec's Implementation Notes and the User's instruction say. A fix Story PR is voided by the same sync, so the wider rule matches the intent. No design edit: AC 1's "feature Story" reads as the common case, and the spec already decided the wider one. |
| Q5 | Does the build need Story 9.26 merged first? | **Yes.** `epics.md:2795`. With N1 open, one stuck setup Story would hold every feature Story of its unit. Build 9.24 after 9.26 lands, as the build order in `current-situation-epic-9-reliability.md` says. |
| Q6 | Should a setup Story of another unit be listed? | **No.** The rule says "of the same unit". A setup Story of another unit moves `staging` too, but that is a Plan-level ordering fact outside this Story and would make units depend on each other. Not covered. |
