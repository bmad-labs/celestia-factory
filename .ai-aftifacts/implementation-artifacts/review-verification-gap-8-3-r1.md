# Verification gap review — Story 8.3, round 1

Lens: `verification-gap-finder`. Target: `git diff f7dafd3..11f6009` on `feat/8-3-plan-names-spec`.
Method: the tree at `11f6009` is copied to `/tmp/verify-gap-8-3/base`; each mutation is applied to a
fresh copy and run with
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q`.
Mutation script: `/tmp/verify-gap-8-3/mutate.py`. Baseline: 7 tests in `test_read_back.py`, 27 in
`test_open_pr_usecase.py`, 18 in `test_po_skill_plan_approval.py`, and 251 in
`test_execute_request_usecase.py` all pass.

No severity, confidence or ranking is assigned below, per the lens.

## Gaps

- **G1 — the `BMAD not installed` body is never produced through `OpenPrUseCase`** — changed:
  `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:135` (`_bmad_installed`), wired at
  `:87`. Impacted site: `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head`
  (`runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:274`), whose worktree has no
  `.claude/skills/bmad-spec/SKILL.md` yet asserts only the path. Existing evidence: the False sentence is
  asserted only against the pure rule, in `runtime/celestia/shared/domain/rules/test_read_back.py:66` and
  again via a direct `read_back(...)` call in `test_po_skill_plan_approval.py:360`; no test asserts the
  body from the use case says "BMAD is not installed". Missing verification: an assertion on
  `github.pulled[0].body` for the not-installed sentence in the default (no skill dir) scenario.
  Demonstration: return `True` from `_bmad_installed` unconditionally — all 27 use-case tests pass, so a
  repo with no BMAD gets a plan that claims `.claude/skills/bmad-spec/` wrote the spec. This is the D5
  condition the Story removes, and the UAT case that observes it live (`TC-8.3-01`) is `NOT RUN`.
  Fix: `patch` — add `assert "BMAD is not installed in this repo" in opened.body` to the positive test
  at `test_open_pr_usecase.py:286`.
- **G2 — the head check reads the local worktree `HEAD`, not the PR branch, and no test can tell them
  apart** — changed: `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:119`
  (`ls_tree(worktree, HEAD)`) and `:110` (`_units_at(worktree, HEAD)`), while the PR opens on
  `request.branch` at `:101`. Impacted site: every `kind: plan` open, through
  `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head`
  (`test_open_pr_usecase.py:274`). Existing evidence: `_plan_files` (`test_open_pr_usecase.py:58`) writes
  every fixture key as `"HEAD:" + path`, and `FakeGit.file_at`/`ls_tree` (`runtime/celestia/modules/publishing/usecases/fakes.py:147-155`)
  return only keys for the exact ref asked. The fixture therefore cannot express "branch tip lacks the
  file while local HEAD has it". Missing verification: a test where `HEAD` holds the spec and
  `refs/heads/<branch>` does not, asserting `CF101`; and a `file_at`/`ls_tree` read of the branch ref.
  Demonstration: no mutation can be written against the current fixture, because `files` holds no
  `refs/heads/<branch>:` key and the branch tip cannot be made to disagree with `HEAD`. In use, a PO that
  commits but does not push opens the PR at the remote branch tip, which lacks `SPEC.md`; the check
  passes on local HEAD, the read-back claims the PR already holds it, and every test stays green. Fix:
  `patch` — pass `request.branch` to `_affected_units`/`_refuse_unwritable_paths`, read
  `refs/heads/<branch>`, and key the fixture on that ref so the unpushed case goes red.
- **G3 — the `path` half of the `(id, path)` comparison is untested** — changed:
  `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:108-111`. Impacted site: a plan that
  changes an existing unit's `path`; covered by `test_should_name_only_the_added_unit_when_staging_already_holds_another`
  (`test_open_pr_usecase.py:346`), which varies the `id`, never the `path` for one `id`. Existing
  evidence: search of `test_open_pr_usecase.py` finds no base/head pair with the same unit id and two
  paths. Missing verification: a test with `spec-reset` on `origin/staging` at
  `.ai-aftifacts/specs/spec-old/SPEC.md` and at `HEAD` at `.ai-aftifacts/specs/spec-reset/SPEC.md`,
  asserting the new path is named and head-checked. Demonstration: compare by `unit.id` only — all 27
  tests pass, so a moved unit path is treated as already merged: no spec section, no head check. Fix:
  `patch` — add that test; it goes red on the id-only mutation.
- **G4 — no Plan test asserts the SHA the gate merges** — changed: the criterion-4 claim in
  `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md:217-220` rests on
  `test_should_refuse_cf401_when_the_record_names_another_sha`
  (`runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:611`). That test pins the
  Decision Record SHA; `test_should_refuse_cf101_before_reading_the_plan_when_the_pr_is_not_at_the_asked_sha`
  (`:1854`) pins a moved head; neither reads the merge event's SHA on the Plan path. Existing evidence:
  the Plan positive test `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it`
  (`:1712`) asserts only `len(_events(world.github, "merge")) == 1` and `approved_by` on the branch plan.
  Missing verification: `_events(world.github, "merge")[0][2]` equals the approval commit that carries
  `approved_by`. Demonstration: change `_merge_plan` to `self._merge_pr(pr, sha, ...)` at
  `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:751-753` — all 251 delivery
  tests pass, so a merge that lands the pre-approval head (no `approved_by` stamp) ships undetected.
  Fix: `patch` — assert the merge SHA in `:1712` and that `git show <merge sha>:<PLAN_INDEX>` holds
  `approved_by`.
- **G5 — only the first affected unit is checked, and no test has two** — changed:
  `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:120` (`for unit in units`). Every
  fixture (`test_open_pr_usecase.py:45`, `_plan_text`) makes one unit per plan in the path-check tests.
  Missing verification: two added units where the second `path` is absent from the head, asserting the
  refusal names the second path. Demonstration: `for unit in units[:1]` — 27 tests pass. Fix: `patch`
  (one extra unit in the refusal test) or `defer` if the one-unit-per-PR rule makes two affected units
  impossible; the design (`spec:86`, "one unit, one Plan PR") suggests the latter.
- **G6 — only the first quick path is listed, and no test has two** — changed:
  `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:86`. Same fixture limit as G5.
  Missing verification: two quick units, both paths in `**The spec**`. Demonstration:
  `spec_paths = (...)[:1]` — 27 tests pass. Fix: `defer` for the same one-PR-one-unit reason, or fold
  into the G5 test.
- **G7 — the step-3 copy of "commit every named file before the PR opens" is unpinned** — changed:
  `skills/factory-po/SKILL.md:450-452`. The identical instruction at the Plan PR section is asserted
  (`test_po_skill_plan_approval.py:367`, `"commit them before you run \`celestia pr open\`"`), so
  deleting the step-3 copy leaves 18 tests green. Missing verification: step 3 keeps the rule. Fix:
  `defer` — the instruction survives in the Plan PR section, so the behaviour is still stated once.
- **G8 — "the PO corrects the plan instead of asking again" is half-pinned** — changed:
  `skills/factory-po/SKILL.md:425`. Existing evidence: `test_po_skill_plan_approval.py:366` asserts only
  `"Correct the plan" in plan_pr`. Missing verification: the `"do not ask the User again"` clause.
  Demonstration: delete that clause, keep `"Correct the plan"` — 18 tests pass, so the skill may tell the
  PO to ask again for a path it got wrong. Fix: `patch` — assert `"do not ask the User again"` in
  `plan_pr`.

## Mutation ledger

| Mutation | Tests run | Result | Red test |
| --- | --- | --- | --- |
| spec section after always-review | read_back, skill | red | `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed` |
| always report BMAD installed (rule) | read_back, skill | red | same, `[False-…]` |
| spec section even with no path | read_back, skill | red | `test_should_name_the_three_sections_in_order…` |
| drop head-membership check | open_pr | red | `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold…` |
| drop `plan_pr_only` check | open_pr | red | `test_should_refuse_cf101_naming_the_path_when_…_outside_the_plan_globs` |
| check after `find_pr` | open_pr | red | `…branch_does_not_hold…` (lookups non-empty) |
| affected compares id only | open_pr | **green** | — (G3) |
| every head unit affected | open_pr | red | `test_should_name_only_the_added_unit_when_staging_already_holds_another` |
| all flows in the spec part | open_pr | red | `test_should_leave_a_project_unit_path_out_of_the_spec_part…` |
| `_bmad_installed` always true | open_pr | **green** | — (G1) |
| `_bmad_installed` always false | open_pr | red | `test_should_name_the_bmad_spec_folder_when_the_repo_installs_it` |
| spec paths never fed to `_text` | open_pr | red | `test_should_open_the_plan_when_…_in_the_head` |
| question drops the path clause | skill | red | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` |
| spec-commit rule removed from Quick flow | skill | red | same |
| "Correct the plan" removed | skill | red | same |
| step-3 spec-commit sentence removed | skill | **green** | — (G7) |
| only first affected unit checked | open_pr | **green** | — (G5) |
| only first quick path named | open_pr | **green** | — (G6) |
| Plan merge at pre-approval sha | delivery (251) | **green** | — (G4) |
| base read at `HEAD` instead of `origin/staging` | open_pr | red | `test_should_open_the_plan_when_…_in_the_head` |
| head check at `origin/staging` instead of `HEAD` | open_pr | red | same |
| "do not ask again" clause removed | skill | **green** | — (G8) |
| question names path but not source | skill | red | skill test |

## The four asked questions

1. **Criterion 1, order.** Pinned twice. `read_back` order: `test_read_back.py:75` asserts
   `GAPS < SPEC < ALWAYS_REVIEW`, and the skill question order: `test_po_skill_plan_approval.py:365`
   asserts `asked < stories < opened`. The "before the ask" half is pinned only as "the spec-commit
   sentence is above `### The User's approval of the plan`" (`:364`); removing that sentence from the
   Quick flow goes red, but the source-of-the-spec clause never reaches the body via a use-case test
   (G1). The read-back itself is composed at `pr open`, after the answer, so "before the ask" is the
   skill text only.
2. **Criterion 2, real ref or fake.** Fake. `FakeGit.file_at`/`ls_tree` derive from one dict keyed
   `HEAD:<path>` (`fakes.py:147-155`, `test_open_pr_usecase.py:58`). The ref string `HEAD` is pinned
   (a read at `origin/staging` goes red), but local HEAD versus the PR branch tip is not (G2). The only
   real-ref observation is `TC-8.3-02`, status `NOT RUN`.
3. **Criterion 3, message names the path.** Yes. Both refusal tests assert the path is in
   `raised.value.message` (`test_open_pr_usecase.py:305`, `:325`), and the code is checked as
   `ErrorCode.INPUT_INVALID` (CF101). The "instead of asking again" half is unpinned (G8).
4. **Criterion 4, which test proves the merged commit.** `test_should_refuse_cf401_when_the_record_names_another_sha`
   (`test_execute_request_usecase.py:611`) proves the record must name the requested head, and
   `test_should_refuse_cf101_before_reading_the_plan_when_the_pr_is_not_at_the_asked_sha` (`:1854`)
   proves a moved head is refused. The SHA the gate actually merges is asserted nowhere on the Plan
   path (G4).

## Where fakes return what the code expects

- `FakeGit.files` keys on `HEAD:` (`test_open_pr_usecase.py:58-64`). The membership check reads `HEAD`,
  so the fixture is written in the shape the code asks for. A branch-tip mismatch cannot be expressed
  (G2).
- `YamlPlanRepository` is the real implementation (`test_open_pr_usecase.py:41`), and `plan_pr_only` is
  real, so the plan parse and the globs are not mocked away.
- The skill test calls `read_back` directly (`test_po_skill_plan_approval.py:360`), duplicating the
  rule test and bypassing `_bmad_installed` (G1).
- `FakeGitHub.merge_pr` records the SHA in the `merge` event
  (`test_execute_request_usecase.py:152-158`); no Plan test reads `merge[2]` (G4).

## What was read

`read_back.py` and `test_read_back.py`; `open_pr_usecase.py` and `test_open_pr_usecase.py` (whole);
`test_po_skill_plan_approval.py`; the Plan merge branch of `execute_request_usecase.py:704-765` and
`:1848-1970`; the Plan-merge tests of `test_execute_request_usecase.py`; `FakeGit` and `FakeGitHub`;
`skills/factory-po/SKILL.md` (diff and the four touched places); the three `TC-8.3-*` cases and their
`test-plan.md` rows. Repo-wide greps: `read_back(`, `BMAD is not installed`, `The spec**`.
