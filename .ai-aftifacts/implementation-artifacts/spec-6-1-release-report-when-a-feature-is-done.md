---
title: '6.1 Release report when a Feature is done'
type: 'feature'
created: '2026-11-06'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '62c6385'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.issue.open.md'
deferred:
  - summary: >-
      `modules.md` has no `AnnounceReleaseUseCase` row and no `delivery.release` loop entry.
    evidence: >-
      The approved plan makes the loop entry the trigger and defers the design row. `modules.md`
      `:157` names `GradeReadinessUseCase` and its `readiness` entry only, so the delivery table and
      the loop entry list lag the code. Blocker: one row in
      `designs/01-project-structure/modules.md`, by design correction (tier: doc). Severity: low.
  - summary: >-
      `agent.issue.open.md`'s Release report example heads its second section `## How to try it`, not
      `## How to try it on staging` as the Story asks.
    evidence: >-
      `03-ingress-api/rpc/agent.issue.open.md:56` carries the shorter heading in the body example, and
      the same string is in `_api.json` and `openrpc.json`. The skill follows the Story's wording, so
      the code and the Story agree and only the design example differs. Blocker: one example body in
      `03-ingress-api/` and two rendered copies (tier: doc). Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the User learns that a Feature is ready only by following the board. FR-13 asks for one
plain GitHub issue when a work unit is done, so the User knows when to test and what to look at.

**Approach:** the runner only detects. A pure rule answers every work unit whose Stories are all
`status: done`, the `delivery` loop entry `release` puts one `notice` item per ready unit in the DM's
inbox and wakes it, and the DM writes the Release report with `celestia issue open`. The report is
planned User work (SM-9), never an Escalation (SM-1).

## Boundaries & Constraints

**Always:** one notice per work unit and Story count, keyed `runner:release:<unit>:<n>`; the summary
names the fetched tip's short SHA; a tree that is not a repository, a tree with no HEAD, a missing plan
or an invalid plan logs and writes nothing; a repeat loop at one plan writes no second item, while a
unit that gains a Story reports once more when that Story is done; the DM writes the prose; the issue
carries `factory:release` and is assigned to the User; the body opens with one plain sentence that names
the short SHA and holds the three sections `## What was built`, `## How to try it on staging`,
`## What to check`.

**Never:** no new record kind; no edit under `.ai-aftifacts/planning-artifacts/`; no run-state word, Lab
name or record id in the issue body; no Escalation; no product-code read beyond the unit, its Story
specs and `app_start_command`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| READY | every Story of the unit is `done` | one `notice` item, `ref` the unit path, summary naming the unit and the tip's short SHA, then one DM wake | N/A |
| PARTIAL | one Story is `in-review` | nothing written, no wake | N/A |
| NO_STORY | the unit has no Story | nothing written | N/A |
| REPEAT | the same loop runs twice | one item, one wake | N/A |
| GAINED | the unit gains a Story, then that Story is `done` | a second item keyed by the new Story count | N/A |
| TWO_UNITS | two ready units | two items in plan order, two wakes | N/A |
| NOT_A_REPO | the readiness worktree is not a repository | nothing written | one warning |
| NO_HEAD | the worktree has no HEAD | nothing written | one warning |
| MISSING_PLAN | `staging` holds no plan | nothing written | one log line |
| INVALID_PLAN | `staging` holds a broken plan | nothing written | one warning naming the read |
| LOST_APPEND | the inbox write fails | no wake | one warning; the next loop retries |
| WAKE_FAILS | the item is written, the wake fails | the item stays | one warning |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/release_report.py` -- new: `ready_units`.
- `runtime/celestia/modules/delivery/usecases/announce_release_usecase.py` -- new: `execute_loop`.
- `runtime/celestia/modules/delivery/delivery_controller.py` -- `release()` after `readiness()`.
- `runtime/celestia/modules/delivery/delivery_module.py` -- loop entry `delivery.release`.
- `runtime/celestia/apps/runner_app.py` -- build it over the fetched `staging` readiness worktree.
- `skills/factory-delivery-manager/SKILL.md` and
  `shared/files/repositories/test_delivery_manager_skill_release.py` -- `## Release report` between
  `## Readiness drop` and `## Park a waiting Story`.
- `tests/uat/harness/story-3-7/fake-gh.py` -- keep `--assignee`.
- `tests/uat/testcases/TC-6.1-01…03`, `tests/uat/test-plan.md` -- the user-visible proof.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/rules/release_report.py` and its test -- the pure rule.
- [x] `modules/delivery/usecases/announce_release_usecase.py` and its test -- one notice per unit.
- [x] the controller, the module entry and `runner_app.py` -- the loop carries it.
- [x] `skills/factory-delivery-manager/SKILL.md` -- the DM writes the report.
- [x] `fake-gh.py`, `TC-6.1-01…03` and `tests/uat/test-plan.md` -- the user-visible proof.

**Acceptance Criteria:**
- Given every Story of a work unit is merged to `staging`, when the loop runs, then one `notice` item names the unit and the DM is woken once; the DM opens one issue assigned to the User with label `factory:release`.
- Given that issue, then it opens with a plain summary and holds `## What was built`, `## How to try it on staging` and `## What to check`, with no run state, Lab name or record id.
- Given a second loop, then no second item and no second issue.

## Implementation Notes

- `plan.index()` reads the plan file once and returns the units and the Stories with their spec status,
  so a loop announces one snapshot; `work_units()` then `stories()` would read two.
- `plan.stories()` reads each Story's spec status from the fetched `staging` tree, so `status: done`
  there proves the merge; the plan's own entry holds no status.
- The entry runs after `delivery.readiness`, which fetches and resets the readiness worktree. It reads
  that tree's `HEAD` and names the short SHA in the summary: if `staging` moves before the User reads
  the report, the claim still holds for the named tip. A tree that is not a repository, or has no
  HEAD, writes nothing, because the last good tip may no longer be the branch's tip.
- The request id carries the unit's Story count, so an unchanged plan writes once while a unit that
  gains a Story reports once more when the new Story is done. The DM's issue id carries the short SHA
  for the same reason.
- The DM owns the prose: the runner cannot know what the Feature does or how the User runs it.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `971 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4946 passed` (baseline 4916 plus 30 tests of this Story).
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, unchanged.

**Falsifiability:**
- `test_should_write_no_second_item_and_no_second_wake_when_the_loop_runs_twice` fails with
  `assert 2 == 1` on `records.appends` when `_announce` stops calling `find_by_request_id`; restored, it
  passes.
- `test_should_write_nothing_when_a_story_is_not_done` and three rule tests fail when `ready_units` drops
  the `all(member.status == DONE …)` filter; restored, all 15 pass.
- Four tests fail, including `test_should_announce_again_when_the_unit_gained_a_story_that_is_now_done`,
  when the request id drops the Story count; restored, 13 pass.
- `test_should_write_nothing_when_the_tree_is_not_a_repository` fails when the `is_repository` guard is
  removed; restored, 13 pass.
- `test_should_announce_a_ready_unit_from_the_readiness_worktree_when_the_release_entry_runs` fails on
  the doorbell (`[]` against one wake line) when `runner_app` passes no `bus`; restored, it passes.
- Removing the prohibition sentence reddens
  `test_should_forbid_the_factory_detail_when_the_dm_writes_the_body`; removing the SM-9 sentence reddens
  `test_should_call_the_report_planned_user_work_and_not_an_interruption`. Both restored, 6 pass.

**UAT:** all three cases pass on the Tart VM `factory-lab`.

| Case | Result | Checks | Run |
| --- | --- | --- | --- |
| `TC-6.1-01` | PASS | 15/15 | `tests/uat/run/2026-11-06-03/` |
| `TC-6.1-02` | PASS | 15/15 | `tests/uat/run/2026-11-06-04/` |
| `TC-6.1-03` | PASS | 5/5 | `tests/uat/run/2026-11-06-03/` |
