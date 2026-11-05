---
title: '5.10 Plan changes inside an Epic merge after review'
type: 'feature'
created: '2026-11-06'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'd4bdd32'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.review.verdict.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/review.verdict.md'
deferred:
  - summary: >-
      `error-codes.md` still gives `CF401` the old message, and the enum must match that table.
    evidence: >-
      The approved plan asked the `CF401` text to cover the approved-unit case.
      `test_error_codes.py` compares every enum message with the design table byte for byte, and
      `planning-artifacts/` is frozen for this Story, so the enum keeps the documented text. The refusal
      messages on the two Plan paths name the reason instead. Blocker: one row in
      `01-project-structure/error-codes.md`, by design correction (tier: doc). Severity: low.
  - summary: >-
      A project-flow Story spec is not a Plan path, so the running-spec rule is reachable only on the
      quick flow.
    evidence: >-
      `plan_pr_only` allows `.ai-aftifacts/specs/**`, `epics.md`, `sprint-status.yaml`,
      `epic-*-context.md` and `factory-plan.yaml`. A project-flow spec lives at
      `.ai-aftifacts/implementation-artifacts/spec-<id>-*.md`, so `CF412` answers before the Bronze rule
      can. `story_of_spec` and `running_specs` read both flows and are proved on the quick flow.
      `test_should_refuse_cf412_when_a_plan_pr_changes_a_project_flow_story_spec` pins `CF412` as the
      answer, so the divergence cannot change silently. Blocker: one glob in `plan_pr_only` and the PO
      skill's write list (tier: contract). Severity: medium.
  - summary: >-
      `modules.md` does not say that a `plan/*` verdict skips the run check and CI.
    evidence: >-
      The `SubmitVerdictUseCase` row (`modules.md:285`) still says "refuses before CI and validation
      passed (`CF304`)". A Plan PR has no run and no grade, so `CF304` and the CI/holdout reads are
      skipped and the verdict is the evidence. Blocker: one row (tier: doc). Severity: low.
  - summary: >-
      A Plan PR that adds a work unit only as an `epics.md` heading, never in `factory-plan.yaml`, merges
      on the verdict alone.
    evidence: >-
      `stay_refusal` reads the two plan indexes, so an Epic heading the plan does not register is
      invisible and the PR takes the in-Epic path. The plan is the index: a unit the plan never gains is
      not a unit yet, and the later PR that registers it is refused. Blocker: a rule for an Epic heading
      with no plan entry (tier: contract). Severity: low.
  - summary: >-
      The verdict path now reads the PR head, a `gh pr view` the egress command table does not list.
    evidence: >-
      `CF414` needs the PR head, so every verdict call makes one read (`github.read_pr`). The
      `04-egress-api/github.md` command table lists the review writes and `find_review`, not this read.
      Blocker: one read row and its cost line (tier: doc). Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** every Plan PR needs the User's Decision Record (`_merge_plan` `CF401`), so a small Story edit
inside an Epic the User already approved stops the Factory for an answer the User does not need to give
(FR-5, `ARCHITECTURE-SPINE.md:229`).

**Approach:** split the Plan merge by what the plan change touches. A change that stays inside one work
unit already holding `approved_by:` merges on the Review Lead's `approve` verdict at the head SHA, with no
Decision Record and no approval commit. A new unit, another unit, or an unapproved unit keeps the Decision
Record path. A change to a running Story's spec is refused `CF401` naming Bronze until the DM parks it.
The verdict writer accepts a `plan/*` PR with no `story_id` and no run.

## Boundaries & Constraints

**Always:** the in-Epic path needs all four: no new work unit, the named unit holds `approved_by:` at the
base and at the head, `approve` at the asked SHA, and no changed spec of a running Story; the request's
`work_unit` names the unit the PR changes; a running Story is every state but `parked` and `merged`;
`plan_pr_only` (`CF412`) and the stale-base check (`CF402`) still run on both paths; `shared/domain/`
imports the standard library only.

**Never:** no Decision Record read on the in-Epic path; no approval commit there; no `grade.pr` for a Plan
PR; no CI or holdout read on the `plan/*` verdict; no change to `_merge_story`; no edit under
`.ai-aftifacts/planning-artifacts/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| STAY | revised Story, unit approved at base and head, `approve` | one merge at the asked SHA, check `factory/graded`, no approval commit | N/A |
| NEW_UNIT | the head adds a unit | Decision Record path | `CF401` naming the new unit |
| OTHER_UNIT | a Story or unit outside the named one changes | Decision Record path | `CF401` naming the Story |
| UNAPPROVED | the named unit holds no `approved_by:` | Decision Record path | `CF401` naming `approved_by` |
| STALE_BRANCH | the head plan drops `approved_by:` | Decision Record path | `CF401` telling the PO to rebase |
| NO_VERDICT | no `approve` file at the head SHA | nothing merges | `CF304` |
| RUNNING_SPEC | a changed spec of a `building` Story | nothing merges, no `grade.pr` | `CF401` naming Bronze, Story, path |
| PARKED_SPEC | the same Story `parked` | one merge at the asked SHA | N/A |
| PLAN_VERDICT | `agent.review.verdict` with no `story_id` | verdict file keyed by `pr` and `sha`, no run or CI read | N/A |
| VERDICT_NOT_HEAD | the reviewed SHA is not the PR head | no review, no file | `CF414` |

</frozen-after-approval>

## Code Map

- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:619-650` -- `_merge_plan`;
  `:1340-1460` -- `_check_pr`, `_branch_point`, `_moved_base`, `_check_paths`, `_merge_pr`.
- `runtime/celestia/shared/domain/repositories/plan_repository.py` -- the port; `entries(text)` added.
- `runtime/celestia/shared/files/repositories/yaml_plan_repository.py:59-77` -- `_read`, split so
  `entries(text)` reuses the schema and cross-field checks.
- `runtime/celestia/shared/domain/rules/plan_change.py` -- new: `stay_refusal`, `running_specs`.
- `runtime/celestia/shared/domain/rules/story_spec.py` -- `story_of_spec` for both flows.
- `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py:90-112,183-199` -- the run and CI
  checks; `runtime/celestia/modules/story/models/requests/submit_verdict_request.py:24` -- `story_id`.
- `runtime/celestia/shared/domain/rules/review_verdict.py:120-139` -- the key's `story-or-pr` part.
- `skills/factory-po/SKILL.md` "The User's approval of the plan"; `skills/factory-delivery-manager/SKILL.md`
  "Merge a Plan PR"; `skills/factory-review-lead/SKILL.md` "Post the verdict".

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/repositories/plan_repository.py` -- add `entries(text)` -- the merge path compares two plan texts.
- [x] `runtime/celestia/shared/files/repositories/yaml_plan_repository.py` -- split `_read` into `_entries` and add `entries` -- one set of schema rules.
- [x] `runtime/celestia/shared/domain/rules/story_spec.py` -- add `story_of_spec` -- both flows name a Story.
- [x] `runtime/celestia/shared/domain/rules/plan_change.py` -- add `stay_refusal` and `running_specs` -- pure decisions.
- [x] `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` -- split the base helpers, add `_merge_inside`, parameterise the remedy and detail -- the two Plan paths.
- [x] `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py` and its request -- accept a `plan/*` PR and refuse `CF414` -- the verdict is the evidence.
- [x] `skills/factory-po/SKILL.md`, `skills/factory-delivery-manager/SKILL.md`, `skills/factory-review-lead/SKILL.md` -- the two paths.
- [x] `tests/uat/testcases/TC-5.10-01…04` and `tests/uat/test-plan.md` -- the user-visible proof.

**Acceptance Criteria:**
- Given a Plan PR that changes only Stories of an approved unit and an `approve` verdict at its head, when the DM requests `merge`, then it merges with no Decision Record and no approval commit.
- Given a Plan PR that adds a work unit, when no Decision Record names it, then `CF401` names the new unit and nothing merges; with the record it merges and stamps `approved_by:`.
- Given a Plan PR that changes a running Story's spec, when the DM requests `merge`, then `CF401` names Bronze, the Story and the path, no `grade.pr` is written, and after the Story is parked the same request merges.

## Implementation Notes

- The pre-`_check_pr` tier only picks the remedy text: it reads the `staging` plan; the authoritative
  decision reads the plan at the merge base and at the head, after the base is known. The fake-head test
  stays `CF101` because no git read happens before `_check_pr`.
- `_check_plan_pr` owns the shape checks so the head check can take the tier's remedy.
- `stay_refusal` requires `approved_by:` on both copies: a branch cut before the approval would otherwise
  merge the line away.
- The running-Story guard runs in `_merge_plan` before the tier branch, because AC 3 has no unit
  condition: a new unit must not carry a running Story's spec either. It covers both a changed spec
  (`running_specs`) and a Story the head plan removes (`removed_running`).
- `_check_pr` runs before the fetch and the plan read, so a wrong SHA answers `CF101` even when
  `staging`'s plan will not parse. `_staging_approves` is only a hint for the `CF402` wording.
- A verdict with no `story_id` names a `plan/*` PR only; another branch answers `CF101`, so no Story PR
  can skip the run and CI checks.
- The verdict path's `_owner` uses the PR number in the key's `story-or-pr` part, because a Plan PR has no
  Story id.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `966 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4916 passed` (baseline 4851 plus 65 tests of this Story).
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, unchanged.

**Falsifiability:**
- `test_should_refuse_cf401_naming_bronze_when_a_running_story_spec_changes` fails with an `IndexError`
  (no refusal record) when `_merge_plan` stops calling `_refuse_running`; restored, it passes.
- `test_should_refuse_cf401_naming_bronze_when_a_new_unit_carries_a_running_storys_spec` passes only
  because the guard runs before the tier branch; in `_merge_inside` alone it merges.
- `test_should_refuse_cf402_when_staging_moved_since_the_branch_point_inside_a_unit` fails with no
  refusal record when `_merge_inside` drops `_check_harmless(base, EPIC_REMEDY)`; restored, it passes.

**UAT:** all four cases pass on the Tart VM `factory-lab`.

| Case | Result | Checks | Run |
| --- | --- | --- | --- |
| `TC-5.10-01` | PASS | 9/9 | `tests/uat/run/2026-11-06-01/` |
| `TC-5.10-02` | PASS | 10/10 | `tests/uat/run/2026-11-06-02/` |
| `TC-5.10-03` | PASS | 8/8 | `tests/uat/run/2026-11-06-02/` |
| `TC-5.10-04` | PASS | 6/6 | `tests/uat/run/2026-11-06-01/` |

**Manual checks:**
- `git status --porcelain .ai-aftifacts/planning-artifacts` names no file.
