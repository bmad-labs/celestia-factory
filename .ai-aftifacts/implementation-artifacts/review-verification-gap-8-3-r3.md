# Verification gap review — Story 8.3, round 3 (closing)

Lens: `verification-gap-finder`. Target: `git diff f7dafd3..aab13f5` on `feat/8-3-plan-names-spec`
(head `aab13f5`). Round 1: `review-verification-gap-8-3-r1.md`. Round 2:
`review-verification-gap-8-3-r2.md`. Routing: `triage-8-3-r2.md` (J1-J5). Fixes:
`report-build-8-3-r3.md`.

Method: `git archive aab13f5` is copied to `/tmp/verify-gap-8-3-r3/base`. Each mutation is applied to
one file of that copy, the named test file runs with
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q`,
and the file is restored from `/tmp/verify-gap-8-3-r3/backup/`. Driver:
`/tmp/verify-gap-8-3-r3/mutate.py`. Probes: `/tmp/verify-gap-8-3-r3/probe/test_probe_shapes.py`.
Baseline: 39 in `test_open_pr_usecase.py`, 18 in `test_po_skill_plan_approval.py`, 7 in
`test_read_back.py`, 251 in `test_execute_request_usecase.py` — all pass.

No severity or ranking is assigned below, per the lens.

## J1, J2, J3 and round 2's H5 — pinned or not

| Item | Mutation applied | Red test | Pinned |
| --- | --- | --- | --- |
| J1 folder needs `SPEC.md` | `open_pr_usecase.py:160` `named in head or spec in head` → `named in head or any(entry.startswith(f"{named}/") …)` (the r2 folder rule) | `test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories` (`test_open_pr_usecase.py:414`) | yes |
| J1, second half | `:160` → `if named in head:` (drop the spec half) | `test_should_read_a_unit_path_the_head_holds_under_another_spelling[.ai-aftifacts/specs/spec-reset-…]` (`:402`) | yes |
| J1 spelling | `:159` `spec = f"{named}/SPEC.md"` → `f"{named}/Spec.md"` | the same two folder tests plus the absent-folder test | yes |
| J2 file message | `:165-166` "commit it and push the branch" → "commit the file and push the branch" | `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` (`:303`, asserts `"commit it"` at `:318`) | yes |
| J2 folder message | `:171` "commit that file and push the branch" → "commit it and push the branch" | `test_should_refuse_cf101_naming_the_spec_to_commit_when_the_folder_path_is_absent` (`:434`, asserts at `:447-448`) | yes |
| J2 message selector | `:162` `if path.suffix:` → `if True:` | the two folder tests (`:414`, `:434`) | yes |
| J2 message selector, other way | `:162` → `if False:` | `:303` (`"commit it"` absent from the folder wording) | yes |
| J3 commit and push | `SKILL.md:407-408` "commit and push them before" → "commit them before" | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` (`test_po_skill_plan_approval.py:349`) | yes |
| J3 pushed head | `SKILL.md:408-409` delete "It reads the pushed head, so a commit the push never carried leaves the PR refused." | same test (`:373`) | yes |
| J3 step 3 | `SKILL.md:453` "Commit and push every file" → "Commit every file" | same test (`:374`) | yes |
| H5 message gap (round 2) | covered by the J2 folder-message row | `:434` | **closed** |

Round 2's H5 gap was "the folder refusal still says 'commit it', and no test drives a folder the head
does not hold". Both halves are closed: the wording branches, and `:434` drives a folder the head does
not hold. The refusal names the folder and the `<folder>/SPEC.md` to commit.

## The four criteria, by mutation

| Criterion | Mutation applied | Red test |
| --- | --- | --- |
| 1 — name and source before the ask | `read_back.py:37` section list gains `SPEC` after the gaps | `test_should_name_the_three_sections_in_order_when_a_plan_body_is_composed`, `…keep_every_gap_line…`, `…omit_the_spec_part…` |
| 1 | `read_back.py:38` `if spec_paths:` → `if True:` | `test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit` (`test_open_pr_usecase.py:516`), `test_should_leave_a_project_unit_path_out_of_the_spec_part…` (`:564`) |
| 4 — the merged commit is the approved head | `execute_request_usecase.py:753` `head` → `sha` in the Plan `_merge_pr` | `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it` (`test_execute_request_usecase.py:1712`) |

Criteria 2 and 3 are pinned on every path round 1 and 2 exercised (pushed ref, head tree, plan at the
head, merge base, spelled path, folder, moved path, both units, both paths, both messages, the
refusal before the lookup, "correct the plan, do not ask again"). The two gaps below are the shapes no
test drives.

## Gaps

### 1 — a quick unit whose `path` names a file other than `SPEC.md` opens a Plan PR that claims a spec the head does not hold

- **Changed surface:** `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:160` —
  `if named in head or spec in head:` — the file half accepts any file the plan names, so the check is
  satisfied without a `SPEC.md`; the read-back then prints the fixed sentence at
  `runtime/celestia/shared/domain/rules/read_back.py:22-25` ("the PR already holds it") or `:18-21`
  ("the PR already holds the `SPEC.md` it wrote").
- **Impacted consumer or site:** the Plan body the User approves, composed at
  `open_pr_usecase.py:100` for every `kind: plan` open; reached through
  `_refuse_unwritable_paths` at `open_pr_usecase.py:91`.
- **Existing test evidence:** every quick unit in `test_open_pr_usecase.py` names a `SPEC.md` path
  (`_plan_text` default at `:52`) or a folder (`:399`, `:414`, `:434`). No case names
  `<spec folder>/stories.yaml`, a story spec, or `.memlog.md`. The project-flow case (`:564`) uses
  `epics.md` and is excluded from the spec part, so it does not cover the sentence either. I read the
  whole file; there is no other case with a quick unit path that is not `SPEC.md`.
- **Missing verification:** one case with `flow: quick`, `path: .ai-aftifacts/specs/spec-reset/stories.yaml`
  and only that file in the pushed head, asserting either `CF101` naming the path or a body that does
  not claim a `SPEC.md`.
- **Demonstration:** probe `/tmp/verify-gap-8-3-r3/probe/test_probe_shapes.py` on the copy: the PR opens
  (`pr=42`), the body carries `**The spec**` with `- `.ai-aftifacts/specs/spec-reset/stories.yaml`` and
  "BMAD is not installed in this repo: … and the PR already holds it", and the pushed head holds no
  `SPEC.md`. All 39 open-PR tests stay green. The J1 fix refuses the folder spelling of this plan
  (`:414`) and not the file spelling, so the same defect reaches the User through a different `path`
  string. A `stories.yaml`-only folder and a `stories.yaml` unit path are the same plan.
- **Consequence:** criterion 2 fails while `celestia pr open` answers success: the User approves a head
  with no spec, and the PO's later `SPEC.md` commit moves the head past the answer — the D5 defect
  FR-42 removes. The row also contradicts the design table that makes a quick unit's path
  `<spec folder>/SPEC.md` (`designs/06-data-modeling/README.md:54`), and every example in
  `skills/factory-po/SKILL.md` (`:123`, `:240`, `:314`).
- **Disposition:** `patch` — for a quick unit require `SPEC.md` at `path` when the path already ends in
  `SPEC.md`, else at `path/SPEC.md`; that one expression stays true for the folder and the file
  spellings and leaves project units on the plain membership rule. Add
  `test_should_refuse_cf101_naming_the_spec_when_the_quick_unit_path_names_its_stories` beside `:414`.

### 2 — no test drives a project-flow unit whose `path` is absent from the pushed head

- **Changed surface:** `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:147` —
  `for unit in units:` — the path-membership refusal is flow-agnostic; the 8.3 design says "every
  affected unit is checked" (`spec-8-3-plan-names-the-spec.md:87`).
- **Impacted consumer or site:** a Plan PR that adds or changes a project unit (`epics.md`,
  `sprint-status.yaml`, `epic-N-context.md`) and whose pushed head does not hold the named file.
- **Existing test evidence:** the only project-flow case is `test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one` (`test_open_pr_usecase.py:564`), which puts `epics.md`
  in the head (`held=(path,)`) and asserts only that the body omits the spec part. Every refusal test
  (`:303`, `:322`, `:357`, `:377`, `:414`, `:434`, `:530`) uses the default quick flow. Repo-wide
  search for `_refuse_unwritable_paths` finds the definition and the one call at `:91`, no other
  consumer.
- **Missing verification:** a case with `flow: project`, `path: .ai-aftifacts/planning-artifacts/epics.md`,
  and a head that does not hold it, asserting `CF101` names the path and `github.lookups == []`.
- **Demonstration:** `:147` → `for unit in [unit for unit in units if unit.flow == QUICK_FLOW]:` —
  all 39 tests pass. That filter is the natural misreading of this Story ("`SPEC.md` is a quick-flow
  file"), and it is the diff's own subject. With it, a Plan PR for a project unit opens with the epic
  file missing from the approved head and nothing red.
- **Consequence:** a regression that makes the path check quick-only ships undetected, and criterion 2
  ("the Plan PR already contains the files the plan names") stops holding for project units. Nothing
  in the merge gate re-checks the plan's named files; `_check_harmless` checks the changed paths, not
  the plan's rows.
- **Disposition:** `patch` — one case in `test_open_pr_usecase.py` beside `:357`, reusing
  `_plan_text(…, flow="project", path=".ai-aftifacts/planning-artifacts/epics.md")` with no `held`.

## Answer to the asked question

Yes — criterion 2. A quick unit whose `path` names a file in the spec folder other than `SPEC.md`
(`open_pr_usecase.py:160`) passes the check, the PR opens, and the read-back says the PR already holds
the `SPEC.md` it wrote while the head holds none. The mutation probe at
`/tmp/verify-gap-8-3-r3/probe/test_probe_shapes.py` shows it today, not as a hypothetical.

## Mutation ledger

| Mutation | File | Tests | Result |
| --- | --- | --- | --- |
| r2 folder rule restored (any file under the folder) | use case | open_pr (39) | red — `:414` |
| spec half of the membership dropped | use case | open_pr | red — folder param of `:402` |
| `SPEC.md` → `Spec.md` | use case | open_pr | red — 3 tests |
| file message "commit it" → "commit the file" | use case | open_pr | red — `:303` |
| folder message "commit that file" → "commit it" | use case | open_pr | red — `:434` |
| selector `path.suffix` → `True` | use case | open_pr | red — `:414`, `:434` |
| selector `path.suffix` → `False` | use case | open_pr | red — `:303` |
| guard loop quick-only (probe) | use case | open_pr | **green** — gap 2 |
| quick path `stories.yaml`, head holds it (probe) | use case | probe | PR opens, body claims the spec — gap 1 |
| "commit and push them" → "commit them" | SKILL | skill (18) | red — `:349` |
| delete "It reads the pushed head…" | SKILL | skill | red — `:349` |
| step 3 "Commit and push" → "Commit" | SKILL | skill | red — `:349` |
| section list gains `SPEC` after the gaps | read_back | read_back (7) | red — 3 tests |
| `if spec_paths:` → `if True:` | read_back | open_pr | red — `:516`, `:564` |
| Plan merge at `sha` not `head` | delivery | delivery (251) | red — `:1712` |

## Not observed live

`TC-8.3-01`, `-02`, `-03` stay `NOT RUN`; every claim above is a unit test on fakes. The pushed-tip
read (`origin/<branch>`) and the folder rule still have no real-git observation.

## What was read

`open_pr_usecase.py` (whole), `test_open_pr_usecase.py` (whole), `read_back.py`, `test_read_back.py`,
`test_po_skill_plan_approval.py:300-378`, `skills/factory-po/SKILL.md` (`:70-100`, `:115-125`,
`:228-245`, `:300-320`, `:390-460`), `plan_pr_only.py`, `story_spec.py`, `board.py:150-175`,
`git_cli_api.py` (`file_at`, `ls_tree`, `merge_base`), `fakes.py` (`FakeGit.ls_tree`, `file_at`,
`merge_base`), `execute_request_usecase.py:740-800`, `:1952-1970`, the Plan merge test at `:1712`,
`designs/06-data-modeling/README.md:45-58`, `factory-plan.schema.json:1-45`,
`spec-8-3-plan-names-the-spec.md:1-120`, `triage-8-3-r2.md`, `report-build-8-3-r3.md`,
`review-verification-gap-8-3-r2.md`. Greps: `_refuse_unwritable_paths`, `OpenPrUseCase(`, `SPEC.md`,
`flow="project"`.
