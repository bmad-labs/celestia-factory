# Verification gap review — Story 8.3, round 2

Lens: `verification-gap-finder`. Target: `git diff 11f6009..f617615` on `feat/8-3-plan-names-spec`
(head `f617615`). Round 1 gaps: `review-verification-gap-8-3-r1.md`; routing `triage-8-3-r1.md`;
fixes `report-build-8-3-r2.md`.

Method: the tree at `f617615` is copied from `git archive` to `/tmp/verify-gap-8-3-r2/base`. Each
mutation is applied to one file of that copy, the named test file is run with
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q`,
and the file is restored from `/tmp/verify-gap-8-3-r2/backup/`. Driver:
`/tmp/verify-gap-8-3-r2/mutate.py`. Baseline on the four touched test files: **313 passed**
(`test_read_back.py`, `test_open_pr_usecase.py`, `test_po_skill_plan_approval.py`,
`test_execute_request_usecase.py`), against 303 in round 1.

No severity or ranking is assigned below, per the lens.

## G1–G8, closed or not

| Gap | Mutation applied | Red test | Closed |
| --- | --- | --- | --- |
| G1 | `open_pr_usecase.py:93` `BMAD_SKILL in head` → `True` | `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head` (`test_open_pr_usecase.py:287`) | yes |
| G2 | `open_pr_usecase.py:88` `origin/{request.branch}` → `HEAD` | `test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed` (`:321`) | yes |
| G3 | `open_pr_usecase.py:112` base set and `:114` membership compare by `unit.id` only | `test_should_name_the_unit_again_when_the_plan_moves_its_path` (`:443`) | yes |
| G4 | `execute_request_usecase.py:752` `_merge_pr(pr, head, …)` → `sha` | `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it` (`test_execute_request_usecase.py:1712`) | yes |
| G5 | `open_pr_usecase.py:147` `for unit in units:` → `units[:1]` | `test_should_refuse_cf101_naming_the_second_path_when_the_second_added_unit_is_absent` (`:491`) | yes |
| G6 | `open_pr_usecase.py:92` `spec_paths` tuple → `[:1]` | `test_should_name_both_added_quick_units_when_the_plan_adds_two` (`:510`) | yes |
| G7 | `SKILL.md:452` step-3 "Commit every file the plan names, `SPEC.md` included, before the PR opens" removed | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` (`test_po_skill_plan_approval.py:349`) | yes |
| G8 | `SKILL.md:426` "; do not ask the User again for a path the plan got wrong" removed | same test | yes |

G3 note: the id-only compare needs both the base-set line and the membership line changed. Changing
only the base set makes the tuple test never match, which is the "every head unit affected" shape and
is caught by six other tests; the dedicated G3 test goes red only on the true id-only mutation, which
is the defect round 1 described.

## H1–H5, pinned

| Check | Mutation | Red test | Pinned |
| --- | --- | --- | --- |
| H1 pushed head | `open_pr_usecase.py:88` → `HEAD` | `…file_is_committed_but_not_pushed` (`:321`) | yes |
| H1 head tree | `open_pr_usecase.py:91` `ls_tree(head_ref)` → `ls_tree("HEAD")` | same, plus 10 others | yes |
| H2 no plan at head | `open_pr_usecase.py:123` `if units is None:` → `return []` | `test_should_refuse_cf101_naming_the_plan_when_the_pushed_head_holds_no_plan[None]`, `[   \n]` (`:340`) | yes |
| H2 blank plan | `if text is None or not text.strip():` → `if text is None:` | same test, `[   \n]` parameter | yes |
| H3 flag from head tree | `:93` → `bmad_installed = False`; and `ls_tree("HEAD")` for the flag | `test_should_name_the_bmad_spec_folder_when_the_repo_installs_it` (`:413`) | yes |
| H4 merge-base side | `:133` `merge_base(origin/staging, head_ref)` → `origin/staging` tip | `test_should_check_the_merge_base_not_the_staging_tip_when_staging_holds_the_unit` (`:459`) | yes |
| H5 `..` refusal | `or ".." in path.parts` removed | `test_should_refuse_cf101_as_outside_the_plan_paths_when_the_unit_path_climbs_out` (`:376`) | yes |
| H5 one spelling | `named = path.as_posix()` → `named = unit.path` | `test_should_read_a_unit_path_the_head_holds_under_another_spelling[./…]` (`:401`) | yes |
| H5 folder membership | `and not any(entry.startswith(f"{named}/") …)` → `and True` | `…[.ai-aftifacts/specs/spec-reset]` (`:401`) | yes |
| H5 folder in the body | `spec_paths = tuple(_plan_path(…)` → `tuple(unit.path …)` | `…[./…]` (`:401`) | yes |
| H5 folder message | no test drives a folder path the head does not hold | **none — see the gap below** | **no** |

Also re-run from round 1 and still red: the refusal before `find_pr` (five refusal tests assert
`github.lookups == []`), the plan-glob refusal (`plan_pr_only` → `False`), and the membership refusal
(`if named not in head …` → `if False`, three tests). Criterion 4's other half, "a later commit needs a
new answer", is still pinned: `_check_pr(state, sha)` → `state.head_sha` goes red at
`test_should_refuse_cf101_before_reading_the_plan_when_the_pr_is_not_at_the_asked_sha` and at
`test_should_refuse_cf101_when_the_pr_is_not_a_plan_pr_at_the_asked_sha[…-not at the approved]`.

## The four criteria

1. **Criterion 1, name and source before the ask.** Pinned. Absent BMAD: G1. Present BMAD: H3. Order:
   the skill test's `asked < stories < opened`, the spec-rule index before the approval heading, and
   `read_back`'s section order. Mutation of any of these goes red.
2. **Criterion 2, the PR head holds what the plan names.** Pinned. The pushed ref (H1), the plan at
   that ref (H2), the merge-base side (H4), the spelled path and its folder (H5), the first-unit and
   first-path truncations (G5, G6), the moved path (G3), and the fixture key (T1) each have a test that
   dies.
3. **Criterion 3, `CF101` naming the path, before the lookup.** Pinned. Both messages carry the path,
   `plan_pr_only` and the membership check each have a red mutation, and a refusal moved after
   `find_pr` goes red on the `lookups == []` assertion. "Correct the plan, do not ask again" is the
   skill clause G8 pins.
4. **Criterion 4, the merged commit is the approved head.** Pinned. `merge[2]` equals the approval
   commit, the approval commit differs from the pre-approval head, and `git show <sha>:<PLAN_INDEX>`
   holds `approved_by` (`test_execute_request_usecase.py:1726-1730`). The moved-head refusal is pinned
   separately.

No criterion can pass while its behaviour is removed. On this lens, the criteria are **clean**.

## Gap

- **The folder-path refusal still says "commit it"** — `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:160`.
  Triage H5 asked "Say 'commit a file under `<path>`' when the path is a folder"; the code has one
  message for both shapes, and a folder path with nothing under it answers "…holds neither it nor a
  file under it; commit it before `celestia pr open`". Observed on the copy:
  `CF101 … `.ai-aftifacts/specs/spec-reset` is the path work unit spec-reset names … commit it …`.
  No test drives that case, so the wording half of H5 is unpinned. Fix: branch the message on whether
  `named in head` or only a prefix matched, and add one case with a folder path the head does not hold.
  This does not touch a criterion; the reference still names the path.

## Not observed live

All three UAT cases stay `NOT RUN` for this round; every claim above is a unit test on fakes. The
pushed-tip read (`origin/<branch>`) has no real-git observation yet.

## What was read

`open_pr_usecase.py` (whole, before and after), `test_open_pr_usecase.py` (whole), `read_back.py`,
`plan_pr_only.py`, `own_branch.py`, `fakes.py` (`FakeGit.file_at`, `ls_tree`, `merge_base`),
`git_cli_api.py` (`file_at`, `ls_tree`, `merge_base`, `push`), the Plan merge of
`execute_request_usecase.py:704-765` and `:1952`, the Plan-merge tests at `:1712` and `:1854`,
`test_po_skill_plan_approval.py:349-380`, the skill diff at `:70-76` and `:451-462`, and
`triage-8-3-r1.md` / `report-build-8-3-r2.md`.
