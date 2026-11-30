# Plan report — Story 8.3, the plan names a spec the PO can write

Date: 2026-11-29. Baseline `f7dafd3`, branch `main`, tree clean except the two pre-existing untracked
evidence folders under `tests/uat/run/2026-11-10-01/`, which the plan did not touch.

Artifact: `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md`. Files created: the
spec and this report. No source, test, design, skill or `epics.md` change was made.

## Contract check first

The contract the leader settled is buildable without a design edit:

- The work unit `path` is already required in `factory-plan.schema.json:21-37`. No spec field is added.
- No `agent.pr.open` field is added. The ingress request table
  (`designs/03-ingress-api/rpc/agent.pr.open.md`) has no spec field, and a new field would need
  `03-ingress-api/_api.json` and the generated `agent_command_catalog.py` regenerated — design edits the
  Story forbids. The plan file is the source instead: `PlanRepository.entries(text)`
  (`plan_repository.py:29-35`) reads a plan at any ref, and `execute_request_usecase.py:1029` already
  does exactly that.
- `CF101` is `INPUT_INVALID` (`error_codes.py:21-22`); the plan reuses it and adds no code.
- The writable rule is `plan_pr_only` (`plan_pr_only.py:17-34`), the code form of AD-23's Plan row
  (`ARCHITECTURE-SPINE.md:567`). The check calls it; it copies no globs.
- Criterion 4 is AD-16 (`ARCHITECTURE-SPINE.md:455-474`) and is already built by Story 8.2.

So the epic context's stale row ("`open_pull_request_request.py`: a `spec_path` field") is not followed.
The report records why, and the spec's Open questions table gives the evidence.

## The design in one paragraph

`OpenPrUseCase` gains a `PlanRepository`. For `kind: plan` it reads `factory-plan.yaml` at `HEAD` and at
`origin/staging`; a unit is affected when its `(id, path)` is new or changed there. Every affected unit's
`path` must pass `plan_pr_only` and must be in the head tree (`GitApi.ls_tree`); else `CF101` names
`path`. The read-back gains `**The spec**` between `**Gaps**` and `**Always review**` for affected quick
units: the path, and where `bmad-spec` comes from (`.claude/skills/bmad-spec/` when the worktree holds
it, else BMAD is not installed and the PO wrote `SPEC.md` itself). The PO skill names the path and the
source in the split question, tells the PO to write the spec when BMAD is absent, and to commit every
named file before the PR opens.

Why the plan file is the source and not a request field: the manifest is the plan, one PR carries one
unit, and the runner can compare two refs for free. It also keeps the read-back generated from facts
rather than from a PO-supplied string.

## Files the build will touch

Production: `skills/factory-po/SKILL.md` (four places), `shared/domain/rules/read_back.py`,
`modules/github_writes/usecases/open_pr_usecase.py`, `apps/runner_app.py` (pass `merge_plan` to the use
case).

Tests: `shared/domain/rules/test_read_back.py`, `modules/github_writes/usecases/test_open_pr_usecase.py`,
`modules/github_writes/test_github_writes_controller.py`, `test_github_writes_module.py`.

UAT: three `TC-8.3-*` cases and three rows in `tests/uat/test-plan.md`.

Untouched: `epics.md`, every design file, `factory-plan.schema.json`, `open_pull_request_request.py`,
`error_codes.py`, the generated catalog.

## Tests, one per criterion

| Criterion | Test |
| --- | --- |
| 1 path and source before the ask | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks`; `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed` |
| 2 head holds the files | `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head`; `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` |
| 3 unwritable `path` | `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs` |
| 4 approved head merges | existing `test_should_refuse_cf401_when_the_record_names_another_sha` (`test_execute_request_usecase.py:611`) and `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` |

Extra: `test_should_name_the_bmad_spec_folder_when_the_repo_installs_it`; two no-unit tests
(`test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit`,
`test_should_name_only_the_added_unit_when_staging_already_holds_another`).

The criterion 1 test pins order, not presence: the spec rule's index is before the approval section's
heading, and the question's "its `path` and where `bmad-spec` comes from" is before "and every Story you
will write", which is before "Open no Plan PR". Criterion 4 reuses the gate test and the 8.2 skill test;
it builds no second copy.

## Gates the build must run

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

No design file changes, so no `designs/tools/` render or check.

## UAT

Three cases, one `start`, headless VM:

- `TC-8.3-01`: no BMAD; the PO's question names a spec path and says BMAD is not installed, with no Plan
  PR.
- `TC-8.3-02`: the PR head at the record holds `SPEC.md` and `stories.yaml`; the record's `sha` is that
  head; no commit follows before the merge.
- `TC-8.3-03`: a plan unit whose `path` is `src/uat-spec.md`; `celestia pr open` answers `CF101` naming
  the path from the PO's pane; no PR exists for that branch.

The setup deploys the runtime to the product's `origin/main` (`.factory-runtime/celestia/` and `VERSION`)
and the PO skill to `.claude/skills/factory-po/` on `main` and `staging`, as
`current-situation-epic-8.md:35-36` says. The court is reset as TC-8.1-01, keeping `registry/runtime.json`.
`tart-box status` and `tart list` are read before the run and after `tart-box stop`.

## Open questions

None unanswered. The spec's table answers eight, each with `file:line`; the two that change behaviour
most are: (a) no request field, because the plan is the source and a field needs a design edit; (b) a
project-flow unit gets no spec part, because `bmad-spec` writes only the quick flow's `SPEC.md`.

## Deferred

- The Delivery Manager skill's `CF402` text (`skills/factory-delivery-manager/SKILL.md:330`), already
  deferred by Story 8.2; outside this Story's one-skill scope.
- `P_DECISION.schema.json:75-91` requires only `work_unit` for `split`; a design correction, behaviour
  safe because the gate refuses a record with no PR and SHA.

## Risks the build should watch

1. `PlanRepository.entries` validates the plan, so a broken plan now answers `CF610` at `pr open` before
   the path check. Correct, but it is a new refusal on that path.
2. The affected-unit comparison reads `origin/staging`. A stale remote ref can make a merged unit look
   new; comparing `(id, path)` keeps the body from naming it again, and its path is valid anyway.
3. A plan that adds a project unit whose `epics.md` is absent at head now answers `CF101`. That is the
   intended AC2 rule; a project-flow UAT would confirm it, and the quick-flow case is the criterion's
   named proof.
4. The read-back's absent-BMAD sentence is a claim about the worktree at `pr open`; the existence check
   for `SPEC.md` is what backs it.
