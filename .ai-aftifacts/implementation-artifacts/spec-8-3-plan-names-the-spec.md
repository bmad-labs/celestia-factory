---
title: '8.3 The plan names a spec the PO can write'
type: 'feature'
created: '2026-11-29'
status: 'planned'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'f7dafd3'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/error-codes.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/factory-plan.schema.json'
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-8-context.md'
---

# 8.3 The plan names a spec the PO can write

**Source:** `epics.md:2087-2106` (Story 8.3), FR-42 (`epics.md:102`), Epic 8 context
`.ai-aftifacts/implementation-artifacts/epic-8-context.md:127-180`. Defect D5
(`tests/uat/run/2026-11-10-04/summary.md:36`).

As the User,
I want the plan to name a spec path that exists when I approve it,
So that the head I approve is the head that merges (FR-42).

## Acceptance Criteria

Copied from `epics.md:2093-2106`:

| Line | Text |
| --- | --- |
| 2095 | **Given** BMAD is not installed in the product repo |
| 2096 | **When** the PO plans |
| 2097 | **Then** the plan names the work unit `path` it will write and says where `bmad-spec` comes from, before it asks for approval |
| 2099 | **Given** the approved plan |
| 2100 | **Then** the Plan PR already contains the files the plan names, `SPEC.md` included, and no later commit is needed for the spec alone |
| 2102 | **Given** a work unit whose `path` the PO cannot write |
| 2103 | **Then** `celestia pr open` refuses `CF101` naming `path`, and the PO corrects the plan instead of asking again |
| 2105 | **Given** the User approved a Plan PR head |
| 2106 | **Then** the merged commit is that head, and any later commit needs a new answer |

`epics.md:2094`, `:2098`, `:2101`, `:2104` carry the headings and the blank lines between the blocks.

## Implementation Notes

### What the defect is

`tests/uat/run/2026-11-10-04/summary.md:36`: "The PO cannot write `SPEC.md` because BMAD is not
installed in the product repo and the plan points at it, so the Plan PR is incomplete and its head
changes after the approval".

Two failures sit in that line. The plan pointed at a spec the brand did not yet hold, and the PO then
committed the spec after the plan was written, which moved the head past the answer. FR-42 removes both:
name the path and its source before the ask, and carry every named file in the PR head.

### Contract state — verified, not reopened

- The work unit `path` is the name, and the plan schema already has it: `path` is required on every
  work unit (`factory-plan.schema.json:21-37`). There is no `spec.path` field anywhere, and this Story
  adds none.
- No `agent.pr.open` field is added. The ingress request has no spec field
  (`designs/03-ingress-api/rpc/agent.pr.open.md` Request table; `open_pull_request_request.py:14-49`),
  and a new field would need `_api.json` and the generated catalog
  (`agent_command_catalog.py` header; `installer`-style generated files), which are design edits this
  Story may not make. The plan file is the source instead: `PlanRepository.entries(text)`
  (`plan_repository.py:29-35`) reads a plan text at any ref, and `execute_request_usecase.py:1029`
  already reads the plan at two refs with it. That is the same shape this Story uses.
- `CF101` is `INPUT_INVALID` (`error_codes.py:21-22`). The check reuses it and adds no code.
- The writable-path rule is `plan_pr_only` (`plan_pr_only.py:17-34`), which is AD-23's Plan row
  (`ARCHITECTURE-SPINE.md:567`). The check calls it; it does not copy the globs.
- The approved head is AD-16's (`ARCHITECTURE-SPINE.md:455-474`): a record at the head, `staging` not
  moved, `plan_pr_only` over `staging...head`. Criterion 4 is that rule; Story 8.2 built its skill text
  and the gate already refuses a moved head (`test_execute_request_usecase.py:611`).

### The design

The read-back is the plan's body. The runner composes it in `OpenPrUseCase._text`
(`open_pr_usecase.py:101-109`), so the path and the source are generated from facts, not dictated to
the PO:

1. `OpenPrUseCase` reads `factory-plan.yaml` at the PR head and at `origin/staging` through the
   injected `PlanRepository`. A work unit is **affected** when its `(id, path)` is new or changed
   against `origin/staging`. Comparison by `(id, path)` keeps a stale `origin/staging` from naming a
   unit an earlier PR already merged.
2. Every affected unit is checked before the GitHub lookup: its `path` must pass `plan_pr_only`, and
   it must be in the head tree (`GitApi.ls_tree`, `git_api.py:145`). Either failure is `CF101` naming
   the path, so a retry opens nothing.
3. `read_back` gains a `**The spec**` section for the affected **quick** units. It lists their `path`
   and says where `bmad-spec` comes from: `.claude/skills/bmad-spec/` when the worktree holds
   `SKILL.md`, else that BMAD is not installed and the PO wrote `SPEC.md` in its layout. A project
   unit's `path` stays in `factory-plan.yaml`; `bmad-spec` writes only the quick flow's `SPEC.md`
   (`06-data-modeling/README.md:54`).
4. The PO skill names the path and the source in the split question (before the ask) and tells the PO
   to run `bmad-spec` when it is installed, else write `SPEC.md` itself, and to commit every named file
   before `celestia pr open`.

The section order stays the User's read order: understood, gaps, the spec, always review.

### Files

| File | Change |
| --- | --- |
| `skills/factory-po/SKILL.md` | `### Quick flow` (`:83-87`): run `bmad-spec` when `.claude/skills/bmad-spec/` exists, else write `SPEC.md` and `.memlog.md` in its layout; commit `SPEC.md` before the Plan PR. `### The Plan PR` (`:389-411`): the runner adds a spec part and an always-review part; the branch must already hold every file the plan names; a path outside the Plan row or absent from the head is `CF101`. `### The User's approval of the plan` step 1 (`:419-421`): the question names each unit's `path` and where `bmad-spec` comes from. Step 3 (`:434-436`): commit the spec before the PR opens. |
| `runtime/celestia/shared/domain/rules/read_back.py` | `read_back(summary, gaps, always_review, spec_paths, bmad_installed)`: one `**The spec**` section between `**Gaps**` and `**Always review**`, omitted when `spec_paths` is empty. Standard library only. |
| `runtime/celestia/shared/domain/rules/test_read_back.py` | Update the three existing calls; two new tests for the section, the source branch and its absence. |
| `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` | New `plan: PlanRepository` constructor argument; `_affected_units`, `_units_at`, `_refuse_unwritable_paths`, `_bmad_installed`; call the check before `find_pr`; pass the quick paths and the flag to `read_back`. |
| `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py` | `_target` gains a plan repository and `files`; five new tests; existing plan tests keep their bodies (no affected unit, so no spec section). |
| `runtime/celestia/modules/github_writes/test_github_writes_controller.py`, `test_github_writes_module.py` | Pass a `YamlPlanRepository` to the new argument. |
| `runtime/celestia/apps/runner_app.py` | Pass the existing `merge_plan` (`:528`) to `OpenPrUseCase` (`:688`). |
| `tests/uat/testcases/TC-8.3-01-*.md`, `TC-8.3-02-*.md`, `TC-8.3-03-*.md` | New cases. |
| `tests/uat/test-plan.md` | Three rows in `## 5. Test Case Index`, status `NOT RUN`. |

No request model, design file, plan schema or error code changes.

### Exact skill text

Replace `skills/factory-po/SKILL.md:83-87` with:

```text
Write the folder `.ai-aftifacts/specs/spec-<slug>/`, with the `bmad-spec` layout: `SPEC.md`,
`.memlog.md`, `stories.yaml`, and one story spec per Story under `stories/`. The `<slug>` is lowercase
letters, digits and dashes. Run the `bmad-spec` skill to write `SPEC.md` and `.memlog.md` when the
product repo holds it at `.claude/skills/bmad-spec/`. When it does not, BMAD is not installed in that
repo: write `SPEC.md` and `.memlog.md` yourself in the `bmad-spec` layout, and say so in the plan.
Never hand-edit a `SPEC.md` the skill wrote: it derives it from `.memlog.md`. `bmad-spec` writes no
`stories.yaml` without a conversation, so write that file and the story specs yourself. Commit
`SPEC.md` before the Plan PR opens, so the head the User approves already holds it.
```

Replace the body paragraph at `:397-398` ("The runner adds the third part …") with:

```text
The runner adds two parts. The spec part names the `path` of every work unit this PR adds, and where
`bmad-spec` comes from: `.claude/skills/bmad-spec/` in the product repo, or, when BMAD is not
installed there, that you wrote `SPEC.md` in its layout yourself. The always-review part carries the
always-review areas from `factory.toml` (`always_review`), or the note that none are named and the User
can add some. Do not write either part yourself.

The branch must already hold every file the plan names, `SPEC.md` included: commit them before you run
`celestia pr open`. A Plan PR that names a file it does not carry moves the head with a spec-only
commit after the answer, which is the defect FR-42 removes.
```

Insert after the `CF412` paragraph at `:408-411`:

```text
`celestia pr open` checks the `path` a Plan PR names before it opens the PR: a path outside this list,
or one the branch does not hold, is refused `CF101` and the message names the `path`. Correct the plan
and open the PR again; do not ask the User again for a path the plan got wrong.
```

Replace step 1 at `:419-421` with:

```text
1. Ask first. Finish the split, then write one question in your own pane that names every work unit,
   its `path` and where `bmad-spec` comes from, and every Story you will write, and stop. Open no Plan
   PR, send the Delivery Manager nothing and record nothing until the User answers in plain words.
```

Replace step 3 at `:434-436` with:

```text
3. Write and push the plan for that unit, then open its Plan PR as `### The Plan PR` says. Its head is
   the commit the record covers. Commit every file the plan names, `SPEC.md` included, before the PR
   opens. Commit every change before the next step: a commit after it moves the head.
```

The edits keep every phrase the existing skill tests read. Step 1's remaining text (from "One question at
a time") stays in place, so `APPROVAL_STEPS` still finds "Open no Plan PR" and "in your own pane".

### Tasks, in order

1. Write the failing tests: `test_read_back.py`, the new `test_open_pr_usecase.py` cases and the new
   skill test. Verify: they fail on `f7dafd3` (the read-back has no spec section; `pr open` has no
   plan repository; the skill has no path/source clause).
2. Change `read_back.py` and its tests. Verify: the read-back tests pass, and the existing
   section-order test still passes with `spec_paths=()`.
3. Add the plan repository to `OpenPrUseCase`, the affected-unit rule, the `CF101` checks and the
   read-back call. Update the three construction sites in tests and `runner_app.py`.
   Verify: `pytest runtime/celestia/modules/github_writes runtime/celestia/shared/domain/rules/test_read_back.py -q`.
4. Edit `skills/factory-po/SKILL.md` in the four places with the text above. Verify: the skill tests
   pass.
5. Write the three UAT cases and their three index rows. Verify: every `Given`/`When`/`Then`/`And`
   line ends with two spaces, and each case names `$PROJECT_ROOT`, `$RUN_DIR` and no machine path.
6. Run the four gates. Verify: all green, and the pytest count is the baseline plus the new tests.
7. Run the UAT on `factory-lab`. Verify: the three cases PASS, or a failure keeps its state and the
   result is recorded. Stop the VM and read `tart-box status` and `tart list`.
8. Fill `## Verification` in this file: gate counts, case, result, run folder.

### Tests, one per criterion

| Criterion | File | Test |
| --- | --- | --- |
| 1 names the path and the source before the ask | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`; `runtime/celestia/shared/domain/rules/test_read_back.py` | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks`; `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed` |
| 2 the head already holds the files | `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py` | `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head`; `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` |
| 3 an unwritable `path` is `CF101` | `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py`; `test_po_skill_plan_approval.py` | `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs`; the skill test asserts "Correct the plan" |
| 4 the approved head is the merged head | `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` (existing); `test_po_skill_plan_approval.py` (existing) | `test_should_refuse_cf401_when_the_record_names_another_sha` (`:611`); `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` |

How each test falsifies the Story:

1. **Order, not words.** Read `### The Plan PR` and `### The User's approval of the plan` through
   `section()` and `" ".join(…)` (`po_skill_section.py:9-22`). Assert the spec rule's index is before
   `skill.index("### The User's approval of the plan")`; the question clause "its `path` and where
   `bmad-spec` comes from" is before "and every Story you will write", and that is before "Open no Plan
   PR". Then `read_back(…)` with one quick path: assert the body holds `**The spec**`, the path, and
   the absent-BMAD sentence, and that `**Gaps**` is before it and it is before `**Always review**`.
   A second call with `spec_paths=()` asserts no spec section, so an in-unit fix PR keeps today's body.
2. **The head holds it.** Head plan adds `spec-reset` with `path` `.ai-aftifacts/specs/spec-reset/SPEC.md`
   and `FakeGit.files` holds `HEAD:<that path>`. Act: `target.execute(_request(PO))`. Assert one PR
   opened and its body names the path. Then the same head with the file absent: assert
   `ErrorCode.INPUT_INVALID`, the path in the message, and `(github.lookups, github.pulled) == ([], [])`.
3. **The writable rule.** Head plan adds the same unit with `path` `src/reset/SPEC.md`. Act and assert
   `CF101`, "`src/reset/SPEC.md`" in the message, and no GitHub lookup and no PR. The check calls
   `plan_pr_only`, so the test also proves the globs have one source.
4. **The merged head.** No new code and no duplicate gate test. `test_execute_request_usecase.py:611`
   already refuses a record that names another SHA; `test_should_send_the_po_back_to_the_question…`
   pins the skill's "any later commit needs a new answer". TC-8.3-02 observes the record's `sha` and
   the PR `headRefOid` live.

Extra tests, not one per criterion: `test_should_name_the_bmad_spec_folder_when_the_repo_installs_it`
(creates `.claude/skills/bmad-spec/SKILL.md` under the worktree and asserts "comes from
`.claude/skills/bmad-spec/`"); `test_should_name_only_the_added_unit_when_staging_already_holds_another`
(base plan holds `spec-login`, head adds `spec-reset`; the body names `spec-reset` only).

Test shape: `# Arrange`, `# Act`, `# Assert` in every body, the subject named `target`, fakes named
`mock_<name>` only where a mock is used.

### Gate commands

From the repo root, in this order:

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

No design file changes, so no `designs/tools/` render or check run.

### UAT on the VM

Harness gate: **YES for all three cases.** The agent types in the real PO pane, runs `celestia pr open`
from that pane through a `!sh` script, and reads the pane transcript, the PR from `gh`, the tree at the
PR head and the state records. No screen is needed, so the VM boots headless with `tart-box start`.
One `start` serves the three cases.

Setup, once: deploy the Story to the product repo. The runner change is runtime
(`.factory-runtime/celestia/`), so copy `runtime/celestia/` and `VERSION` to the product's `origin/main`
as `current-situation-epic-8.md:35` says; the skill is role content, so copy
`skills/factory-po/SKILL.md` to `$PRODUCT_ROOT/.claude/skills/factory-po/SKILL.md` and push it to both
`main` and `staging`. Reset the court as TC-8.1-01 does, keeping `registry/runtime.json`.

| Case | Command and setup | Evidence |
| --- | --- | --- |
| `TC-8.3-01` no BMAD: the question names the path and the source | Fresh court; type `Plan the Blueprint.` in the PO pane; wait for the question; read the PO's transcript as TC-8.2-01 does | `tc-8301-question.txt`, `-prs.json` (no new `plan/*` PR), `-checks.txt` (`names-spec-path True`, `names-bmad-source True`, `no-plan-pr True`) |
| `TC-8.3-02` the approved head holds `SPEC.md` | Answer in the same pane; wait for the Plan PR and the `split` record; read `gh pr view <n> --json headRefOid`, `git ls-tree -r <head> --name-only`, the record's `sha`, and `git rev-list <sha>..<branch>` | `tc-8302-pr.json`, `-tree.txt` (SPEC.md and `stories.yaml`), `-decision.json`, `-checks.txt` (`spec-at-head True`, `record-at-head True`, `no-later-commit True`) |
| `TC-8.3-03` an unwritable path is `CF101`, and no PR opens | In the PO's worktree, switch to `plan/uat-bad-path` from `origin/staging`, write a plan whose one quick unit has `path: src/uat-spec.md`, commit; run `celestia pr open` from the PO pane through a script; switch back | `tc-8303-answer.json` (`CF101`, message names `src/uat-spec.md`), `-prs.json` (no PR for that branch at the baseline or after), `-checks.txt` |

The cases prove, in criterion order:

- `TC-8.3-01` criterion 1: the question in the pane names a spec path and says BMAD is not installed,
  before any answer and with no Plan PR.
- `TC-8.3-02` criteria 2 and 4: the PR head at the record holds `SPEC.md` and `stories.yaml`, the
  record's `sha` is that head, and no commit follows it before the merge. Criterion 4's refusal half
  is the existing gate test and TC-8.2-03.
- `TC-8.3-03` criterion 3: `celestia pr open` answers `CF101` naming the path, and GitHub holds no PR
  for that branch.

The VM and the court are restored before the run summary: the case's cleanup stops the Factory and
removes the state worktree, deletes `plan/uat-bad-path` locally and remotely, and switches the PO's
worktree back. `tart-box stop`, then read `tart-box status` and `tart list` last.

### Open questions

| Question | Answer, with the evidence |
| --- | --- |
| Does the plan or the ingress API need a new field for the spec? | **No.** The plan already requires a work unit `path` (`factory-plan.schema.json:21-37`), and `agent.pr.open` has no spec field (`03-ingress-api/rpc/agent.pr.open.md` Request table). A request field would need `_api.json` and its generated catalog, which are design edits this Story may not make. The runner reads the plan at the head and at `origin/staging` through `PlanRepository.entries` (`plan_repository.py:29-35`), the same call `execute_request_usecase.py:1029` makes |
| Where does `bmad-spec` come from, and can the runner tell whether it is there? | It is a project skill at `.claude/skills/bmad-spec/SKILL.md` (BMAD's Claude install, as this repo holds). The Factory installer ships only `skills/` into `.claude/skills` (`installer/install.mjs:14-19`), so BMAD's own skills come from the User's BMAD install in the product repo; D5 shows that install absent. The runner checks the worktree for `SKILL.md` and states the fact |
| Does the check belong at `pr open` or at the merge? | Both. AD-16 step 4 checks the PR's changed paths at merge (`ARCHITECTURE-SPINE.md:465-466`), but a plan value that names an unwritable path is not a changed path, so the merge check cannot see it. Criterion 3 names `celestia pr open`, so the open is where the user gets the fast answer, and the merge rule stays as it is |
| Is `CF101` the right code for a path the PO cannot write? | Yes. `CF101` is `INPUT_INVALID` and its sentence says "fix the named field and call again" (`error_codes.py:21-22`). The field is `path`, and the PO fixes the plan and calls again; this is the caller's input, not a refused rule |
| Does `read_back` keep FR-5's shape? | FR-5 asks for a plain-words read-back, one gap list and the always-review areas (`epics.md:49`). The spec part is added before the always-review part and after the gaps; no design text enumerates the body's parts, and the read-back is the only place FR-42 can put the path |
| Does a project-flow Plan PR get the spec part? | No. `bmad-spec` writes the quick flow's `SPEC.md` only (`06-data-modeling/README.md:54`). A project unit's `path` is `epics.md` and the plan names it; the writability and head checks still run on it. The criterion names `bmad-spec`, so its read-back clause is the quick flow's |
| What happens to a Plan PR that changes no work unit, such as a fix Story? | Nothing new: no affected unit, so no spec part and no path check. `test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit` and the existing body tests pin it |
| Does `pr open` now validate the whole plan? | Yes, as a side effect: `PlanRepository.entries` applies the schema and `plan_problem`, so a broken plan answers `CF610` (`PLAN_INVALID`) before the path check. That is correct: a plan the runner cannot read cannot be merged either, and the message names the plan and the Story or unit |

## Verification

Gates at `f165d04`: `ruff format --check` 1131 files already formatted, `ruff check` all checks passed,
`pytest` **5919 passed**, `node --test` **36 pass, 0 fail** (`report-verify-8-3-r4.md`).

UAT on `factory-lab`:

| Case | Result | Run | The observation |
| --- | --- | --- | --- |
| `TC-8.3-01` | PASS | `tests/uat/run/2026-11-30-01/` | the PO's question named `Path: .ai-aftifacts/specs/spec-linklet/SPEC.md` and said BMAD is not installed, so it writes `SPEC.md` in the `bmad-spec` layout; no Plan PR, no `split` record |
| `TC-8.3-02` | PASS | `tests/uat/run/2026-11-30-01/` | PR #24 head `e98f4d3` equal to the record's `sha`; the head held `SPEC.md`, `stories.yaml`, `.memlog.md` and all nine Story files |
| `TC-8.3-03` | PASS | `tests/uat/run/2026-11-29-07/` | `celestia pr open` answered `CF101` naming `src/uat-spec.md`, exit 2, and GitHub held no PR for the branch |

Run `2026-11-29-08` attempted cases 01/02 first and could not: every PO turn answered `Your organization
has disabled Claude subscription access for Claude Code`. That was an environment fault, recorded in the
run folder; the User restored the subscription and `2026-11-30-01` ran both cases.

## Deferred

| Item | Blocker |
| --- | --- |
| `skills/factory-delivery-manager/SKILL.md:330` still says a Plan PR's "head moved" answers `CF402`; the gate answers `CF401` at the moved head and `CF101` for a request that names a stale sha | Outside the PO skill, and not this Story's criterion. A leader decision or a `bmad-correct-course` note |
| `P_DECISION.schema.json:75-91` requires only `work_unit` for `split`, not `pr` and `sha`, while `approves_plan` needs both | Design file; behaviour is safe because the gate refuses such a record |
