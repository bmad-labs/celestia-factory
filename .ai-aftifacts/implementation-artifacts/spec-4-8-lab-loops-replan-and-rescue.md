---
title: 'Story 4.8: Lab loops, replan and rescue'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '36ec3d3'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
deferred:
  - summary: >-
      The claim refusal at the Lab loop cap is `CF413`, and no design row names it as a claim check.
    evidence: >-
      `can_claim` answers the claim refusals and `CF413`'s message already "names the failed check"
      (`error-codes.md:40`), but the canon claim row names seven checks only (`designs/README.md:163`), so the
      cap is a check the design does not carry. Blocker: the design package, which this Story may not edit;
      the clause is one line in `designs/README.md:163` and one in `error-codes.md:40`, for
      `bmad-correct-course`.
  - summary: >-
      A Dev Agent that ends turns forever without committing writes no result, so the Story stays
      `building` and nobody sees it until Story 4.11's health check.
    evidence: >-
      `build_outcome` answers None for a turn that committed nothing past `baseline_revision` and left
      the spec short of `in-review` or `blocked`, so `ReadBuildResultUseCase._read` writes nothing, rings
      nobody and ends no session. A live Dev Agent session keeps `ReconcileRunsUseCase` away, and the
      run's own log shows no result and no reason. Blocker: Story 4.11's `health.digest` owns the
      stuck-Lab signal (`epics.md:1454`).
  - summary: >-
      A rescue Escalation leaves the Story where it is until Story 4.9 parks it.
    evidence: >-
      The canon parks a Story that carries an open Escalation (`designs/README.md:180`), and that move is
      Story 4.9's (`epics.md:1404-1422`). Until then the Story sits in `building` or `validating` and its
      Lab holds it, which `CF405` reports. Blocker: the `parked` move, which Story 4.9 owns.
  - summary: >-
      A `parked → claimed` resume and a `merging → claimed` resume spend no Lab loop, and no code requires
      an open Escalation before a Story parks.
    evidence: >-
      `LAB_LOOP_MOVES` names `building → claimed` and `validating → claimed` only (`run.py:45`), so both
      resumes leave `lab_loop` alone, which is the canon's rule for a resume (`designs/README.md:175`).
      The canon also parks a Story that carries an open Escalation (`designs/README.md:180`), but
      `SetRunStateUseCase` accepts a `parked` move with no open Escalation. Blocker: Story 4.9 owns park
      and resume (`epics.md:1404-1420`).
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A failed build or validation has no way round the Lab loop. The counter exists and nobody
reads it (`timings.py:10-11` has `LAB_LOOP_CAP` and `LAB_REPLAN_CAP` with no consumer), a `blocked` build
leaves the Dev Agent session alive so the DM's re-dispatch is refused `CF602`
(`dispatch_story_usecase.py:_refuse_while_live`), and nothing stops a fourth, fifth or hundredth attempt.
So a Story that cannot be fixed either stalls forever or loops forever, and the User hears about neither
(FR-8, FR-30).

**Approach:** Two code pieces and one skill section. The runner ends the Dev Agent session on a `blocked`
result as well as an `in-review` one, so the DM's re-dispatch can start a fresh session (`story-end`,
`epics.md:1328-1329`, AD-1 `:125`). `can_claim` refuses the claim that would start a fifth Lab loop with
`CF413`, naming the loops spent and the rescue Escalation. The `factory-delivery-manager` skill then owns
the model's part: one loop per failure while `lab_loop` is under 3, one replan at 3, a rescue Escalation at
4; an intent gap goes to the PO or the Architect on the help ladder; deferred work leaves the build with a
reason in the DM's Diary or a Story request to the PO; a small Story may take a lighter loop that still runs
the App Validator and never skips a review step.

## Boundaries & Constraints

**Always:** the cap and the replan come from `LAB_LOOP_CAP` and `LAB_REPLAN_CAP`
(`configuration.md:84`); only `building → claimed` and `validating → claimed` count a Lab loop
(`run.py:45-46`, `designs/README.md:167,169`); a new Dev Agent session keeps the Story's `lab_loop`; the
rescue Escalation says what was tried, the options and the recommendation in plain words
(`epics.md:1396`, `designs/README.md:199`); the DM raises no Escalation it can settle itself; every loop
runs the App Validator and no loop skips a review step (`epics.md:1402`); `shared/domain/` imports the
standard library only.

**Never:** do not add a record kind, an error code, a config key or a `run.state-changed` field; do not
edit the design package; do not reset `lab_loop`; do not let a Story start a fifth Lab loop; do not let a
`parked` resume or a review send-back spend a Lab loop; do not skip the App Validator or a review step in
the lighter loop.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| BLOCKED_SEND_BACK | run `building`, one `blocked` result | the Dev session ends `story-end`; the DM's claim records `lab_loop` +1; a fresh session starts on the same worktree | the claim stands while the old process lives; `ReconcileRunsUseCase` re-dispatches it |
| VALIDATION_LOOP | run `validating`, validation failed | `validating → claimed` records `lab_loop` +1 | as BLOCKED_SEND_BACK |
| THIRD_LOOP | `lab_loop` 3 | the claim is allowed and records 4; the DM replans once | N/A |
| CAP_SPENT | run `building`, `lab_loop` 4 | the claim is refused, nothing appended | `CF413` naming the loops and the rescue Escalation |
| PARKED_RESUME | run `parked`, `lab_loop` 4 | the claim is allowed; `lab_loop` unchanged | N/A |
| REVIEW_SEND_BACK | run `reviewing`, `lab_loop` 4 | the claim is allowed; `review_cycle` +1 | N/A |
| NEW_SESSION | a claim, then `claimed → building` | `lab_loop` keeps its count | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/entities/run.py:45-52` -- `LAB_LOOP_MOVES` and `REVIEW_CYCLE_MOVES`; `move` (`:96-107`) already counts both. Nothing changes here.
- `runtime/celestia/shared/domain/entities/test_run.py:121-155` -- the counting table and the `from_records` case where a move names no counter and keeps the count. The "never reset" rule is already pinned.
- `runtime/celestia/shared/domain/constants/timings.py:9-11` -- `LAB_LOOP_CAP = 3`, `LAB_REPLAN_CAP = 1`, no consumer today.
- `runtime/celestia/shared/domain/rules/can_claim.py:34-87` -- the claim order; the loop check joins it after `held_elsewhere` (`:74-80`) and before the pause.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:158-174,225-248` -- `_check_claim` calls `can_claim`; `_fields` writes both counters from the moved run. No change.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:99-106` -- the one `StopSessionCommand`, for `in-review` alone.
- `runtime/celestia/shared/domain/rules/build_result.py:98-101` -- the missed-flip branch; a turn that commits nothing past the claim and leaves the spec short of `in-review` or `blocked` now answers no result.
- `runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py:304-315` -- `test_should_wake_the_dm_and_keep_the_dev_agent_when_the_result_is_blocked`, the test this Story inverts.
- `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:_refuse_while_live` -- `CF602` while a live Dev Agent holds the Story, which is why the session must end first.
- `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:84-105` -- retries a `claimed` Story whose dispatch was refused, so a claim taken during the shutdown window recovers.
- `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:652-664` -- the one existing loop test (`building → claimed` records 1); the new rows follow it.
- `runtime/celestia/shared/domain/rules/help_ladder.py:32,68-71` -- `ROUTING_AGENTS` holds `po` and `architect`, and `may_answer` lets them answer a `higher` step.
- `runtime/celestia/shared/domain/rules/escalation.py:29,104-120` -- `ESCALATION_ROLES` and `ask_fields`, so `rescue` needs no code change.
- `runtime/celestia/modules/memory/models/requests/add_diary_entry_request.py:11-21` -- `diary add` carries `reason` and `story_id`, so a dropped deferred item keeps its reason.
- `skills/factory-delivery-manager/SKILL.md:67-91` -- the `## Validate a Story` section, and `:90-91`, the `blocked` line the new section replaces.
- `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_validation.py` + `po_skill_section.py:8-22` -- the skill-text test shape to copy.
- `runtime/celestia/apps/runner_app.py` -- no change: both use cases and the `help`, `memory` and `sessions` handlers are already built.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/can_claim.py` -- after the holder check, refuse `CF413` when the Story's own run is in `building` or `validating` and `lab_loop` has reached `LAB_LOOP_CAP + LAB_REPLAN_CAP`; the detail names the loops spent and the rescue Escalation -- the cap must be a refusal, not a note a model may ignore (FR-8, AC 3) -- `test_can_claim.py` (allowed at 3, refused at 4, allowed for a `parked` run at 4, allowed for a `reviewing` run at 4).
- [x] `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py` -- send `StopSessionCommand(agent_id, "story-end")` for every written result, `blocked` included, and say why in the docstring -- AD-1 `:125` and `epics.md:1328-1329` end the Dev session at `blocked`, and `CF602` refuses a dispatch while it lives (AC 1) -- `test_read_build_result_usecase.py::test_should_wake_the_dm_and_end_the_dev_agent_when_the_result_is_blocked` (replaces the keep-the-agent test).
- [x] `runtime/celestia/shared/domain/rules/build_result.py` -- answer no result when the turn committed nothing past the claim and left the spec short of `in-review` or `blocked`, so a harmless `Stop` ends no session and spends no loop; key the written record by the run's `lab_loop` so a re-dispatch at the same HEAD writes its own record, and answer the existing record when a same-content `CF104` comes back -- the two fixes a review found (AC 1) -- `test_build_result.py`, `test_read_build_result_usecase.py`.
- [x] `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py` -- pin four moves: a second `building → claimed` records 2; the claim at 3 records 4; the claim at 4 is `CF413` naming the rescue and appends nothing; `claimed → building` keeps the count, and `parked → claimed` at 4 is allowed -- the counter is built, the cap and the resume edge are not pinned (AC 1, AC 3) -- that file.
- [x] `skills/factory-delivery-manager/SKILL.md` -- a `## Loop a failed Story` section after `## Validate a Story`, and `:90-91` now points at it: read the Story's `lab_loop`; under 3 re-dispatch with the fix list; at 3 replan once; at 4 raise a `rescue` Escalation naming what was tried, the options and the recommendation; an intent gap goes to the PO or Architect on the help ladder; deferred work leaves a Diary entry with its reason or a Story request to the PO; a small Story takes a lighter loop that still runs the App Validator and never skips review -- the model's four decisions (AC 2-5, `skills/factory-delivery-manager/SKILL.md:33-68` style) -- `test_delivery_manager_skill_loop.py`.
- [x] `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_loop.py` -- assert the section's wordings, its order after `## Validate a Story`, and that the numbers it states equal `LAB_LOOP_CAP` and `LAB_REPLAN_CAP` -- a model-driven step needs a text test, and a constant drift must fail it -- that file.
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` -- add this spec's three entries and narrow `:183` to the record field it still waits for -- the register rule.
- [x] `tests/uat/testcases/TC-4.8-*.md` + `tests/uat/test-plan.md` -- one case per line under `## UAT cases`, and one line in TC-4.5-02..04 saying the `blocked` result now also ends the Dev session -- `manual-testing` convention.

**Acceptance Criteria:**
- Given a `blocked` build result, then the Dev Agent session ends with `story-end`, and the DM's `claimed` move records one more `lab_loop` and starts a fresh Dev Agent session on the same worktree (`epics.md:1388-1390`, AD-1 `:125`).
- Given a failed validation, then the DM's `validating → claimed` records one more `lab_loop`; a `reviewing → claimed` records one more `review_cycle` and no loop (`designs/README.md:169,171`).
- Given `lab_loop` at 3, then the claim is allowed and records 4 and the DM replans once; given `lab_loop` at 4, then the claim is refused `CF413` naming the rescue Escalation and nothing is appended (`epics.md:1395-1396`, `configuration.md:84`).
- Given a Story parked at `lab_loop` 4, then its resume claim is allowed and the count does not move (`designs/README.md:175`).
- Given a build that ends `blocked` by an intent gap, then the DM opens one Help Request at its step and the PO or the Architect answers it, or an Escalation carries the gap to the User (`epics.md:1392-1393`, `help_ladder.py:32,68-71`).
- Given deferred work found in a build, then one `diary.journal` entry carries the item and its reason, or the PO Agent is asked for Stories (`epics.md:1398-1399`).
- Given a small Story or a fix, then the lighter loop still runs the App Validator and no review step is skipped (`epics.md:1401-1402`).

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

- **D1 -- what is code and what is skill text.** Code owns the counter (`run.py:96-107`, built), the cap
  refusal (`can_claim`), the session end (`read_build_result_usecase.py:99-106`), and the Escalation and
  Diary records (`escalation.py`, `add_diary_entry_request.py`, both built). The skill owns the four
  decisions a model makes: loop or replan, the fix list, the rescue wording, and the intent-gap and
  deferred-work routes. Nothing else needs a carrier.
- **D2 -- the refusal is `CF413` in `can_claim`, not a new code.** Every claim refusal already lives there,
  and `CF413`'s message already names the failed check (`error-codes.md:40`). The design change it needs is
  one clause in the canon claim row (`designs/README.md:163`) and one in `error-codes.md:40`; it is the
  first `deferred:` entry, for `bmad-correct-course`.
- **D3 -- the cap applies to a claim from `building` or `validating` only.** Those two moves are the loops
  (`run.py:45-46`). A `parked → claimed` resume and a `reviewing` or `grading → claimed` send-back are not
  loops, so the User's answer always restarts the work. Cost: park-and-resume can step past the cap, and
  each park needs an open Escalation (`designs/README.md:180`), so the way past is visible to the User.
- **D4 -- the replan is not a record.** `lab_loop == LAB_LOOP_CAP + LAB_REPLAN_CAP` *is* "the one replan is
  spent", so no field, no record kind and no new state. The skill states the same numbers, and its test
  reads them from `timings.py:10-11`.
- **D5 -- the Dev session ends on `blocked` because the re-dispatch cannot start otherwise.** AD-1 `:125`
  and `epics.md:1328-1329` end the session at `blocked`; `DispatchStoryUseCase._refuse_while_live` answers
  `CF602` while the old process lives. The claim is written first, so `ReconcileRunsUseCase` retries the
  dispatch once the shutdown finishes, and no loop is lost.
- **D6 -- the arithmetic the cap encodes.** Three failed Lab loops spend `lab_loop` 1, 2 and 3; the claim
  at 3 is the fourth attempt and the one replan, and it records 4; the claim at 4 is the fifth attempt and
  is refused, so `epics.md:1395-1396` reads as three loops, one replan, then rescue, not as three attempts
  total.
- **D7 -- a turn end is not a failed build.** A `Stop` fires at every turn end, so a turn that committed
  nothing past the claim and left the spec short of `in-review` or `blocked` answers no result: the Dev
  session stays alive, no loop is spent, and the run waits for the reconcile or health path. A spec that
  already says `in-review` or `blocked` is a verdict and is still read. The cost is that a Dev which ends
  turns forever without committing is invisible until Story 4.11's health check, which is a `deferred:`
  entry.

## UAT cases

The verifier writes one case file per line.

- From a pane registered as `lab-1-dev` with the run at `building`, a `blocked` build result ends the Dev session with one `session.ended` `story-end`, and the DM's `celestia run set` `to: claimed` writes one `run.state-changed` `building → claimed` with `lab_loop: 1` and starts a new `lab-1-dev` session on the same worktree.
- With the run log at `lab_loop: 3`, the DM's claim from `building` is allowed and records 4; with `lab_loop: 4`, the same claim is refused `CF413`, its message names the Lab loops and the rescue Escalation, and the log gains no record; a `parked` run at 4 is allowed and keeps 4.
- A `validating → claimed` re-dispatch records `lab_loop` +1 while `review_cycle` stays, and a `reviewing → claimed` records `review_cycle` +1 while `lab_loop` stays; `claimed → building` after either keeps both counts.

## Verification

**Commands:** run from the repo root, 2026-11-04.
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `903 files already formatted`
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `3807 passed in 115.98s`; baseline 3764 plus 43 new tests
- `node --test "installer/**/test_*.mjs"` -- `tests 36`, `pass 36`, `fail 0`

**Manual checks:**
- A `blocked` result sends `StopSessionCommand(<lab-<n>-dev>, "story-end")` after the DM wake, and an
  `in-review` result still does -- `test_read_build_result_usecase.py`'s two stop tests.
- The claim at `lab_loop` 4 is refused with no record appended, and the claim at 3 records 4 --
  `test_can_claim.py` and `test_set_run_state_usecase.py`'s new rows.
- The DM skill's numbers equal `LAB_LOOP_CAP` and `LAB_REPLAN_CAP` -- `test_delivery_manager_skill_loop.py`.
- A turn that commits nothing and flips nothing writes no result, rings nobody and ends no session; two
  attempts at one HEAD write two records with different `baseline_revision`; a same-content retry answers
  the first record -- `test_build_result.py` and `test_read_build_result_usecase.py`'s new rows.
- The fix list names `celestia handover write --scope story` and the boot read; the intent gap names
  `move-up`, `moved-up` and `higher`; the help section points at the loop section and drops both stale
  triggers -- `test_delivery_manager_skill_loop.py`.

### UAT

Runs `tests/uat/run/2026-11-04-09/` and `tests/uat/run/2026-11-04-10/` on the VM `factory-lab`, headless:
3 PASS, 0 FAIL, 0 BLOCKED; 21 of 21 checks passed. No product defect. No real Claude Code turn ran and no
real GitHub, product repo or User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.8-01 | PASS | `tests/uat/run/2026-11-04-09/` | The `blocked` result wrote one `session.ended` `story-end` for `lab-1-dev`, and the DM's claim wrote one `run.state-changed` `building → claimed` reading `lab_loop: 1` and started a new `lab-1-dev` session on the same worktree (10/10) |
| TC-4.8-02 | PASS | `tests/uat/run/2026-11-04-09/` | At `lab_loop` 3 the claim answered `ok` and recorded 4; at 4 it exited 3 with `CF413` naming the Lab loops and the rescue Escalation and appended no record; the `parked` run at 4 was allowed and kept 4 (5/5) |
| TC-4.8-03 | PASS | `tests/uat/run/2026-11-04-10/` | `validating → claimed` moved `2 2` and `reviewing → claimed` moved `2 3`, then `claimed → building` from the launched pane's boot kept `4 3` (6/6) |

Run `tests/uat/run/2026-11-04-09/` failed TC-4.8-03 on case material only: the seeded `claimed` run let the
runner dispatch its own Dev session, so the case's own boot pane matched no session and answered `CF207`
(4/6). The case was corrected to boot from the dispatched pane, which holds the session lock, and passed in
`tests/uat/run/2026-11-04-10/`.

**AC coverage:** AC 1 to AC 4 are proved by the three cases above. AC 5, AC 6 and AC 7 are skill-only: no
code carrier, so their proof is text, not UAT. AC 5 (the intent gap goes up the help ladder), AC 6 (deferred
work leaves a Diary entry with its reason) and AC 7 (the lighter loop still runs the App Validator and skips
no review) are asserted by `test_delivery_manager_skill_loop.py`, which reads the section's wordings and
checks its numbers against `LAB_LOOP_CAP` and `LAB_REPLAN_CAP`.
