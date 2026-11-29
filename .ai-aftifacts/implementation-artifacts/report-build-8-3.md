# Build report — Story 8.3, the plan names the spec

**Branch**: `feat/8-3-plan-names-spec`, base `f7dafd3`  
**Build commit**: `11f6009d22152a8c0ae93e2d5f07554d753ccdc4` —
`feat(plan): name the spec the PO writes, and refuse a path the plan cannot carry`  
**Plan**: `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md`, approved 2026-11-29  
**Phase**: implement only. The UAT run on `factory-lab` and the plan's `## Verification` section are the
leader's phase; no VM was started.

## Per file

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/shared/domain/rules/read_back.py` | 1-42 | `read_back(summary, gaps, always_review, spec_paths, bmad_installed)`. One `**The spec**` section between `**Gaps**` and `**Always review**`, omitted when `spec_paths` is empty. Two source sentences: `SPEC_FROM_SKILL` and `SPEC_WITHOUT_BMAD`. Standard library only. |
| `runtime/celestia/shared/domain/rules/test_read_back.py` | 1-26, 33, 45 | Imports `SPEC`; the four existing calls pass `(), True`. |
| same | 54-89 | Two new tests: the composed section over both source branches (parametrized), and the section's absence. |
| `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` | 1-30 | Imports `Sequence`, `REMOTE_STAGING_BRANCH`, `WorkUnit`, `PlanRepository`, `PLAN_INDEX`/`plan_pr_only`, `QUICK_FLOW`; constant `HEAD = "HEAD"`. |
| same | 38-68 | Class docstring names the spec part and the `CF101` check; `__init__` gains `plan: PlanRepository` as the last argument. |
| same | 78-100 | `execute` computes the affected units and refuses an unwritable path before `find_pr`, then passes the quick paths and the installed flag to `_text`. |
| same | 105-137 | New `_affected_units`, `_units_at`, `_refuse_unwritable_paths`, `_bmad_installed`. |
| same | 153-160 | `_text(request, spec_paths, bmad_installed)` passes both to `read_back`. |
| `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py` | 12-19, 41-92 | Parser/validator, `PLAN_INDEX` and `YamlPlanRepository` imports; `_plan`, `_plan_text`, `_plan_files`; `_target` gains `files` and the plan repository. |
| same | 118-120, 209-213, 338-349 | The five other `OpenPrUseCase` constructions pass `_plan(tmp_path)`. |
| same | 274-393 | Seven new tests, below. |
| `runtime/celestia/modules/github_writes/test_github_writes_controller.py` | 10-32 | `YamlPlanRepository` passed to `OpenPrUseCase`. |
| `runtime/celestia/modules/github_writes/test_github_writes_module.py` | 13-39 | Same. |
| `runtime/celestia/apps/runner_app.py` | 685-692 | The existing `merge_plan` (`:528`) is passed to `OpenPrUseCase`. |
| `skills/factory-po/SKILL.md` | 83-89 | `### Quick flow`: run `bmad-spec` when `.claude/skills/bmad-spec/` exists, else write `SPEC.md`/`.memlog.md` in its layout; commit `SPEC.md` before the Plan PR opens. |
| same | 400-408 | `### The Plan PR`: the runner adds a spec part and an always-review part; the branch must already hold every named file. |
| same | 422-425 | New paragraph after `CF412`: `CF101` names the `path`; correct the plan, ask again for no path. |
| same | 433-441 | Step 1: the question names each unit's `path` and where `bmad-spec` comes from. |
| same | 442-443 | Step 2 gains "so every work unit and Story the question named is checked" (see deviation 1). |
| same | 450-455 | Step 3: commit every named file, `SPEC.md` included, before the PR opens. |
| `tests/uat/testcases/TC-8.3-01-the-question-names-the-spec-path.md` | 1-177 | New case, `NOT RUN`. |
| `tests/uat/testcases/TC-8.3-02-the-approved-head-holds-the-spec.md` | 1-163 | New case, `NOT RUN`. |
| `tests/uat/testcases/TC-8.3-03-an-unwritable-path-is-refused.md` | 1-180 | New case, `NOT RUN`. |
| `tests/uat/test-plan.md` | 513-515 | Three index rows, status `NOT RUN`. |
| `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md` | whole file | The approved plan, committed with the build as Story 8.2's plan was in `f7dafd3`. |

No request model, error code, design file, plan schema or `_api.json` change. `CF101` and the plan's
required `path` are reused as they are; the writable globs come from `plan_pr_only` only.

## Tests, before and after

| Run | pytest | node |
| --- | --- | --- |
| Baseline `f7dafd3` (brief) | 5,893 | 36 |
| Final `11f6009` | **5,904** | **36** |

+11 pytest: 11 new test cases, 2 of them parametrized into 3 (the source branches). The four gates, pasted:

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5904 passed in 350.33s (0:05:50)

$ node --test "installer/**/test_*.mjs"
ℹ tests 36
ℹ pass 36
ℹ fail 0
```

## New tests and the mutation each kills

Mutations were applied to the committed tree, the named test run, and the file restored with
`git restore`.

| Test | File:line | Mutation that makes it fail |
| --- | --- | --- |
| `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed[True]` | `test_read_back.py:66` | `if spec_paths:` → `if False:`; also the source flip to `SPEC_WITHOUT_BMAD` |
| `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed[False]` | `test_read_back.py:66` | `if spec_paths:` → `if False:` |
| `test_should_omit_the_spec_part_when_the_plan_names_no_path` | `test_read_back.py:80` | `if spec_paths:` → `if True:` (the section renders with no path) |
| `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head` | `test_open_pr_usecase.py:274` | `if spec_paths:` → `if False:` (the body loses `**The spec**`) |
| `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` | `:290` | `if unit.path not in head:` → `if False:` |
| `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs` | `:309` | `if plan_pr_only((unit.path,)) is not None:` → `if False:` (the path is in the head, so only the globs can refuse it) |
| `test_should_name_the_bmad_spec_folder_when_the_repo_installs_it` | `:329` | `_bmad_installed` reads `SPEC.md` instead of `SKILL.md`; also the source flip |
| `test_should_name_only_the_added_unit_when_staging_already_holds_another` | `:346` | `_affected_units` returns every head unit, dropping the `origin/staging` comparison |
| `test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit` | `:362` | Same `_affected_units` mutation: the unchanged unit becomes affected |
| `test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one` | `:377` | `unit.flow == QUICK_FLOW` → `True` (added by deviation 2) |
| `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` | `test_po_skill_plan_approval.py:348` | Deleting "Correct the plan" from the new `CF101` paragraph; the `read_back` half dies with `if False:` |

The existing `test_should_refuse_cf401_when_the_record_names_another_sha`
(`test_execute_request_usecase.py:611`) and `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record`
cover criterion 4; this Story adds no duplicate gate test.

## Deviations

1. **Step 2 gained a clause.** The plan's exact step 1 text replaces "every work unit and Story" with "every
   work unit, its `path` … and every Story you will write". The existing test
   `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section:87` reads
   `"every work unit and Story" in approval`, and the plan also requires the edits to keep every phrase the
   existing tests read. The phrase now sits in step 2: "Read the answer against the question, unit by unit,
   so every work unit and Story the question named is checked." No other existing phrase changed.
2. **A seventh test in `test_open_pr_usecase.py`.** The plan names six (five plus one "extra" the Open
   Questions table calls `test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit`). A mutation of the
   `QUICK_FLOW` filter survived all six, because every fixture unit was quick. One test now pins the plan's
   rule that a project unit's `path` stays in `factory-plan.yaml`. `_plan_text` gained a `flow` keyword;
   fixture lines only.
3. **The `test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit` name.** The plan refers to it in
   the Open Questions table but not in its test tables; it is implemented with that name.
4. **`spec_paths`/`bmad_installed` are required arguments** of `read_back`, no defaults, so a future caller
   cannot silently omit the spec part.
5. **The UAT cases and the spec's `## Verification`.** The cases are written and indexed `NOT RUN`. No case
   ran, so `## Verification` in the plan file is left as "Not run yet" for the leader's UAT phase.

## Accepted, not proven by a test

- `_refuse_unwritable_paths` calls `ls_tree` once per Plan PR, even when no unit is affected. The result is
  unused on that path; it costs one `git` call and protects nothing. Kept for one code path, not a defect.
- The read-back's source sentence for an installed BMAD is proven at the use-case level (a real
  `.claude/skills/bmad-spec/SKILL.md` under the worktree), not on the VM; TC-8.3-01 proves the absent
  branch live.

## Smell check on this diff

Named, own-diff only; none fixed beyond what the change caused.

- **Primitive Obsession**: `bmad_installed: bool` as a positional argument (`read_back.py:24`). Accepted: the
  plan's signature names a flag, and a wrapper type for one source sentence is Speculative Generality.
- **Data Clumps**: `spec_paths` and `bmad_installed` travel together from `execute` to `_text` to
  `read_back` (`open_pr_usecase.py:78-100`, `:153`). Accepted: one caller, two values, no third field in
  sight; a dataclass here is the abstraction the guide forbids for a single caller.
- **Duplicated Code**: `HEAD = "HEAD"` mirrors `execute_request_usecase.py:148`. Accepted: a three-letter
  constant per module beats a new shared module for it.
- No Long Method, Feature Envy or Divergent Change introduced: the new logic sits in four named private
  methods and adds two lines to `execute`.
