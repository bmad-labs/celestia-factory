---
title: '6.5 Next plan ready before the current Epic ends'
type: 'feature'
created: '2026-11-06'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'b13e1bc'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/inbox.item.md'
deferred:
  - summary: >-
      The PO's Plan PR opened from the notice is not exercised by a UAT run.
    evidence: >-
      Opening the next unit's Plan PR is a live Claude turn, which the harness never runs; the cases
      prove the item, its key, its summary and the wake, and the PO skill text is proved by a skill
      test. Blocker: a live PO session in the run (tier: harness). Severity: low; the item is the whole
      deterministic half of AD-20, and the prose stays the User's review.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** at an Epic edge the Labs go idle: nothing asks the PO for the next unit's plan until the
current unit is finished, and the DM has no deterministic trigger to hand over.

**Approach:** the runner does the look-ahead. When a Story moves to `claimed` and no later Story of its
work unit is left in the plan's build order, the runner writes one `notice` to the PO's inbox and rings
the PO. The PO opens the next unit's Plan PR from that item. A new Epic's Plan PR still needs the User's
Decision Record before any Story in it can be claimed (Story 5.10).

## Boundaries & Constraints

**Always:** the rule reads the plan's one global build order; one item per unit per plan path digest,
keyed `runner:next-unit:<unit>:<path digest>`, because a re-planned unit is a new plan state and gets its
own item; the summary names the unit and says the next unit's plan is due; the `ref` is that unit's path
in the Blueprint; one wake after a fresh write; a plan that cannot be read logs and writes nothing; the
claim record stands either way.

**Never:** no raise after the claim record; no new record kind; no second item for the same unit and
path digest; no change to the Decision Record rule of a new unit; no edit under
`.ai-aftifacts/planning-artifacts/`; the DM never waits for the plan and never opens it.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| LAST | the claimed Story has no later Story of its unit | one `notice` to `po`, one wake | N/A |
| MID | another Story of the unit follows in the plan | nothing written, no wake | N/A |
| SINGLE | the unit holds only this Story | one `notice`, as LAST | N/A |
| REPEAT | the same Story claimed again after a park | the key is looked up before the append: no write, no second wake | N/A |
| REPLAN | the same unit with a new path | a second item, keyed by the new path digest | N/A |
| UNKNOWN | the plan does not hold the Story | nothing written | N/A |
| PLAN_FAILS | the plan read raises after the claim record | nothing written | one warning, the claim stands |
| WAKE_FAILS | the item is written, the wake fails | the item stays | one warning; the re-wake check rings again |
| INTERLEAVED | another unit's Story sits between two Stories of this unit | the earlier Story is not last | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/plan_lookahead.py` -- `last_story_of_unit`,
  `next_unit_request_id`.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py` -- `_look_ahead`, called after the
  claim record and before the dispatch; the class docstring names it.
- `skills/factory-po/SKILL.md` -- `### The next unit's plan`.
- `skills/factory-delivery-manager/SKILL.md` -- one paragraph in `## Labs`.
- `tests/uat/testcases/TC-6.5-01…03`, `tests/uat/test-plan.md` -- the user-visible proof.

## Tasks & Acceptance

**Execution:**
- [x] The pure rule and its table test.
- [x] The claim path: the notice, the key, the wake, the unreadable plan, and their unit tests.
- [x] The PO skill section and its test; the DM sentence and its test.
- [x] The three UAT cases and the test-plan rows.

**Acceptance Criteria:**
- Given the last Story of the current work unit moves to `claimed`, then one `notice` waits for the PO
  keyed `runner:next-unit:<unit>:<path digest>` and the runner rings the PO, so the PO opens the next
  unit's Plan PR.
- Given the next unit is a new Epic, then its Plan PR still needs the User's Decision Record before any
  Story in it is claimed; the PO skill says so and `can_claim` refuses `CF413` naming `approved_by:`.

## Implementation Notes

- The rule reads positions, not `Story.order`: the plan's list *is* the build order, and a Story the
  list lacks answers False, so a notice never names a unit the plan does not hold.
- The look-ahead takes one `PlanRepository.index()` snapshot and reads both the build order and the unit
  from it. A second read could see a Plan PR merge between the two, name a unit the caller never held,
  and raise `StopIteration` after the claim record, which would skip the dispatch.
- The key is the unit id plus a 12-character digest of the unit's path: one item per unit per plan path
  digest, and the summary names only the unit. A unit that gains a Story after the first claim therefore
  writes no second item, while a re-planned unit with a new path gets its own item instead of `CF104` and
  a stale pointer.
- The `find_by_request_id` pre-check is what answers a repeat: the item is never handed to the store
  again. The `written.id != item.id` guard after the append stays for the case where the write beats the
  lookup, because the store answers the record a repeated id already wrote; no test pins that guard,
  since the pre-check answers first.
- A unit absent from that snapshot is a warning and no item, not a raise: the claim and its dispatch must
  survive a plan that moved.
- The claim's own checks already read the plan, so a plan that fails on the look-ahead's read is the
  transient case the guard covers; the guard is a warning, never a `CF4xx`, because the claim is a fact.
- The `notice` kind and `WakeAgentCommand` are the release report's pattern (Story 6.1): the runner
  detects, the Agent writes the prose.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `977 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `5006 passed` (baseline 4981 plus 25 tests of this Story).
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, unchanged.

**Falsifiability:**
- `test_should_answer_whether_the_story_ends_its_unit_when_the_plan_is_read` fails on four rows, first
  `the last Story of one unit` with `assert False is True`, when `last_story_of_unit` scans
  `stories[:index]` (the Stories before it) instead of `stories[index + 1 :]`; restored, the 9 tests pass.
  This is what keeps a mid-unit claim from ringing the PO.
- `test_should_look_the_key_up_before_the_append_when_the_unit_already_has_one` fails with
  `assert 2 == 1` on the spied append count when the `find_by_request_id` pre-check is removed: the repeat
  claim hands the item to the store again. Restored, the 94 claim tests pass. This is the guard the repeat
  rule rests on; removing the later `written.id != item.id` guard alone changes nothing, because the
  pre-check answers first.
- `test_should_write_one_notice_from_one_plan_snapshot_when_the_units_move` fails with a bare
  `StopIteration` at `set_run_state_usecase.py:273` when the look-ahead reads `stories()` then `_unit(...)`
  instead of one `index()`: the claim raises after its record and its dispatch never runs. It also fails
  when the `work_units()` read is made, because the unit-less answer then reaches the notice.
- `test_should_write_a_second_notice_when_the_unit_is_replanned_with_a_new_path` fails with
  `Right contains one more item: 'runner:next-unit:epic-4'` when the key drops the path digest, because
  the pre-check then matches the stale item and writes nothing.
- `test_should_warn_that_the_notice_was_not_written_when_the_inbox_refuses` fails when the warning goes
  back to "was lost" without the request id: the append error is not always a lost item.

**UAT:** three cases, run on the Tart VM `factory-lab`.

| Case | Result | Checks | Run |
| --- | --- | --- | --- |
| `TC-6.5-01` | PASS | claim → one PO notice + wake | `tests/uat/run/2026-11-06-07/` |
| `TC-6.5-02` | PASS | mid-unit silent, then the next claim rings | `tests/uat/run/2026-11-06-07/` |
| `TC-6.5-03` | PASS | repeat claim writes nothing | `tests/uat/run/2026-11-06-07/` |

The PO's Plan PR leg is BLOCKED for all three: it needs a live Claude turn the harness does not run.
