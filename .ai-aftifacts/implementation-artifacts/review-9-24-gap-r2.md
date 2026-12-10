# Story 9.24 round 2: verification gap review

Base `c2ba4d68`, head `4349932f` (fix commit `e9814609`). Triage: `triage-9-24-r1.md` (X1, X4-X8).
Own copy at `4349932f`; every mutant applied there only, then restored. Hashes of the six changed files
match `4349932f` after restore (SKILL.md `3f544070`, can_claim.py `f229f54f`, the four test files
`5ad24d11`, `5cdaa28d`, `6294ac81`, `4faca048`).

Question: can each round-2 fix fail a test?

## Required checks

Baseline on the copy: 83 passed. Every mutant below was applied alone, then the named file rerun.

| ID | Mutant | Failing test and line | Result |
| --- | --- | --- | --- |
| X1 | Revert the whole fix: delete the ordering paragraph (`skills/factory-po/SKILL.md:353-354`), restore "front of the `stories` list" and `depends_on: []` in both fix paragraphs | `test_po_skill_setup_stories.py:142-143` (`listed after`), `:151` (fix placement), `test_po_skill_fix_stories.py:50[after that unit's Setup Stories]`, `:50[naming that unit's Setup Stories]`, `:72`, `test_po_skill_user_issue.py:49`; 6 failed, 25 passed | PASS |
| X1 | Revert only fix step 1 placement | `test_po_skill_setup_stories.py:151`, `assert 1 == 2` on "after that unit's Setup Stories" | PASS |
| X1 | Add `` `depends_on: []` `` to a fix step | `test_po_skill_setup_stories.py:153` | PASS |
| X1 | Move the fix Story before its setup Story in the plan the example test builds | `test_should_read_the_plan_when_the_example_gains_a_fix_story_after_its_setup_story` fails at `yaml_plan_repository.py:90`: `Story checkout.fix depends on checkout.setup, which the plan lists after it; move checkout.setup before checkout.fix` | PASS |
| X4 | `lists every` → `may omit every` | `test_po_skill_setup_stories.py:121` only: "the rule must say the Story lists its unit's setup Stories" | PASS |
| X4 | Delete `of the same unit` | `:124` only: "the rule must scope the dependency to one work unit" | PASS |
| X4 | Replace ``in `depends_on` `` with `as a dependency` | `:125` only: "the rule must name the field that holds the dependency" | PASS |
| X5 | Restore "`main` → `staging` sync does not write a merged setup Story's status-only `done` … yet" at `SKILL.md:361` | `:133` (corrected sentence absent) and its absence assertion | PASS |
| X6 | Duplicate "the feature Stories wait for the setup Stories" into `### Setup Stories first`, leave it in `### The Plan PR` | `:163` only: `'the feature Stories wait for the setup Stories' not in '### Setup S…'` | PASS |
| X6 | Delete the prohibition "never that the setup Stories do not block them" (`SKILL.md:431`) | No test. 11 passed. | **FAIL (medium, see finding)** |
| X7 | Restore `claim this Story after its merge` at `can_claim.py:89` | `test_can_claim.py:202`: detail `…after its merge` != `…after its \`done\`` | PASS |
| X8 | Inverted rule (`may omit every`) | `:121` — the old token list passed this; the clause assertion kills it | PASS |

Each of the three X4 clause assertions dies on its own mutant, on its own line, with the other two green.
The `plan_check` example test is red for the right reason (CF610 from `plan_check.py:61-66`). The X6
section assertion is real: a copy of the sentence inside the setup section, with the Plan PR copy kept,
fails only the `not in setup_section` assertion.

## Findings

### The Plan PR gap-list test ignores the half of the sentence that forbids the old wording

- **Changed surface:** the moved gap-list sentence, `skills/factory-po/SKILL.md:430-431`: "When the
  plan holds Setup Stories, say beside the Story list that the feature Stories wait for the setup Stories,
  never that the setup Stories do not block them."
- **Impacted consumer or site:** the PO reading `### The Plan PR` and writing that bullet into every Plan
  PR body, `skills/factory-po/SKILL.md:425-431`.
- **Existing test evidence:** `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:156-163`.
  It asserts the positive phrase in the Plan PR section at `:162` and the phrase's absence from the setup
  section at `:163`. No assertion names the prohibition at `SKILL.md:431`.
- **Missing verification:** an assertion that the forbidden wording ("the setup Stories do not block") is
  absent from `_stated("### The Plan PR")`.
- **Demonstration:** deleting `never that the setup Stories do not block them.` keeps all 11 tests in
  `test_po_skill_setup_stories.py` green. Adding the contradiction "The setup Stories do not block the
  feature Stories." immediately after the pinned sentence also leaves the test green (`1 passed`). The only
  other mention is `tests/uat/testcases/TC-9.24-01-…md:53`, which pytest never runs and which is NOT RUN.
- **Consequence:** a later edit can delete or contradict the prohibition while the suite stays green. The
  Plan PR #158 wording ("the feature Stories do not wait on the setup Stories") can return silently, the
  exact defect X6 moved the sentence to cure.
- **Disposition:** `patch` — add one assertion to `test_should_name_the_setup_wait_in_the_plan_pr_body_when_the_plan_holds_setup_stories`,
  beside `:163`: `assert "the setup Stories do not block" not in plan_pr`. That mutation makes it red.

## Other findings

None. The six round-2 fixes are otherwise verifiable only through the repo's text-assertion convention;
each pins the behavior it changed.

## Verdict

FAIL. 0 high, 1 medium. 6 of 6 round-2 fixes fail a test when reverted; X6's section placement is pinned,
its prohibition is not.
