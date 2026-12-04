---
id: '9.3'
title: 'The build-result waits for the PR and wakes the App Validator'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: 'f998d7c'
deferred:
  - summary: 'The wait for `build_pr_wait_min` starts at the first sighting in the use case memory, so a runner restart restarts the wait (Story 9.3 G1). The planned clean fix is a `GitApi.commit_time` row carrying the spec flip time.'
    owner: '9.13'
  - summary: '`designs/01-project-structure/modules.md:93` does not name the final-save `story-end` behaviour in the `ConfirmFinalSaveUseCase` row (Story 9.3 G3); the code follows CAP-3 and AD-1 end reasons until the tier-detail doc pass.'
    owner: '9.5 doc-fix clause'
  - summary: 'A failed `git fetch` or `gh` read while proving the PR is treated as "not proven", so the read waits and the wait still ends in `blocked`; the reason then names `no PR at <head>` even though the read failed. No record kind carries the read error.'
    owner: '9.3 follow-up'
  - summary: '`runtime/config/factory.toml` holds no `[timeouts]` table, so every install uses RD-1 defaults (5/15/5) until a User writes the table; the schema and `FactorySettings` accept it.'
    owner: '9.3 follow-up'
---

# 9.3 The build-result waits for the PR and wakes the App Validator

Source: `epics.md:2266-2296`. Requirements: FR-8, FR-30. Capability: CAP-3
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:53-68`). Findings D4, D5, J11, J12, J19, J20.

As the User,
I want the Dev session to end only after its PR exists, and the App Validator woken by the runner,
So that review is never asked for a change that does not exist (FR-8, FR-30).

## Story

A Dev turn ends at every `Stop`, background subagent or not, and `ReadBuildResultUseCase` used to write
`run.build-result` for any `in-review` spec and stop the session. The order of record
(`designs/07-sequences/01-claim-and-build.puml:88-112`) puts the push and PR before the result, then rings
the Delivery Manager and the Lab's App Validator, so review is asked only for a change that exists.

The result now waits for two facts: `origin/<story-branch>` names `HEAD`, and the open Story PR's head is
`HEAD`. A spec that has not reached a verdict writes nothing and keeps the session alive. The wait is
`build_pr_wait_min`, read from the config service (RD-1, default 15), and its first sighting stays in the
use case's memory (G1). The late PR rings each Agent once for a recorded `in-review` head; a recorded
`blocked` head keeps its DM item (G2).

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a Dev turn ends with the spec at `in-review` and no open PR at the local `HEAD` | no `run.build-result` is written and the Dev session keeps running | `epics.md:2274-2275` |
| 2 | the remote Story branch holds `HEAD` and an open Story PR has that head | the result is written with that head, the Dev session ends `story-end`, and the runner wakes the Delivery Manager and the Lab's App Validator | `epics.md:2277-2279` |
| 3 | `build_pr_wait_min` passes with no PR at `HEAD` | the result is `blocked` with the reason `no PR at <head>` | `epics.md:2281-2282` |
| 4 | a Dev turn ends while a background subagent builds and the spec is at `draft`, `ready-for-dev` or `in-progress` | no result is written and the session keeps running | `epics.md:2284-2286` |
| 5 | a head that already has a result, and its open Story PR appears later | the runner rings the Delivery Manager and the App Validator once for that head | `epics.md:2288-2289` |
| 6 | a Dev session that ran `final-save` with no stop in progress | it ends `story-end`, its record keeps that reason, and the reconcile pass may re-dispatch the Story | `epics.md:2291-2292` |
| 7 | the App Validator starts | it moves the run to `validating` and the Review Lead's `reviewing` move still refuses `CF304` until CI and validation pass at that SHA | `epics.md:2294-2296` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/delivery/usecases/test_read_build_result_usecase.py` — `test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head`; `test_should_write_no_result_when_the_remote_branch_lags_head_even_with_an_open_pr` |
| 2 | `test_should_write_the_result_end_the_session_and_wake_the_dm_and_the_validator_when_the_branch_and_pr_hold_head`; `test_should_wake_the_dm_and_end_the_dev_agent_when_the_result_is_written` |
| 3 | `test_should_write_a_blocked_result_naming_the_head_when_build_pr_wait_min_passes_with_no_pr`; `test_should_write_nothing_when_the_wait_has_not_passed_at_a_second_read`; `shared/domain/rules/test_build_result.py` — `test_should_answer_the_wait_state_when_an_in_review_head_has_no_pr` |
| 4 | `test_should_write_nothing_when_the_turn_ends_with_the_spec_short_of_a_verdict` (three statuses); `test_should_write_nothing_when_the_flip_is_not_committed_and_the_spec_is_still_in_progress`; `test_should_answer_the_row_outcome_when_the_facts_are_read` rows for the three statuses |
| 5 | `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head`; `test_should_not_ring_the_validator_when_the_recorded_head_is_blocked`; `test_should_answer_the_recorded_result_when_this_attempt_names_the_head` |
| 6 | `modules/sessions/usecases/test_confirm_final_save_usecase.py` — `test_should_record_story_end_when_a_dev_session_saves_with_no_stop_in_progress`; `test_should_keep_the_story_end_record_when_the_window_closed_tick_names_the_same_launch`; `test_should_write_no_end_when_a_non_dev_session_saves_with_no_stop`; `test_should_keep_the_stop_save_when_a_dev_session_saves_inside_a_stop` |
| 7 | `modules/story/usecases/test_set_run_state_usecase.py:1097` proves the `building → validating` move writes the SHA and Lab; `:912-1000` prove `reviewing` refuses `CF304` at an unvalidated SHA. Code already built; no change this Story. |
| config | `shared/config/test_load_config.py` — `test_should_read_the_timeouts_table_when_factory_toml_holds_one`; `test_should_keep_rd_1_defaults_when_factory_toml_holds_no_timeouts_table` |

## Implementation Notes

- **Verdict gate.** `build_outcome` keeps its order of checks. The `head == baseline` shortcut is gone; a
  spec at `draft`, `ready-for-dev` or `in-progress` returns `None` even when HEAD moved past the claim, so
  a background subagent's turn writes nothing. `blocked`, a missing spec, a missing HEAD and an unreadable
  status still write their reasons.
- **PR proof.** `_pr_at_head` reads `current_branch`, refuses a branch outside `story/<id>-`, fetches once,
  compares `origin/<branch>` with `head`, then `find_pr(branch)` and `read_pr(number).head_sha`. All of it
  runs only for a computed `in-review` and only when the attempt has no result yet, or for the late ring.
  A `FactoryError` there answers False and logs: no evidence never writes a result.
- **Wait.** `pr_wait_outcome(outcome, pr_at_head, first_seen_at, now, wait_min, head)` grew the `head`
  argument over the plan's five, because the `blocked` reason names the SHA. `_first_seen` is
  `dict[story_id, datetime]`, so the first sighting needs no record and a restart restarts the wait (G1).
  `build_pr_wait_min` is read through `ConfigRepository.load().factory.timeouts.build_pr_wait_min`; the
  typed `TimeoutSettings` holds RD-1's 5/15/5 defaults.
- **Ring.** `_ring(story_id, lab_id, record, outcome)` keeps the DM item and wake unchanged, and for an
  `in-review` result writes one more `build-result` item to `f"{lab_id}-validator"` with `ref` the result id
  and a summary naming `head[:12]`, then wakes it. A failed wake logs; the written item stays.
- **Late ring.** `result_for_head(records, head)` answers the current attempt's last result naming the head.
  `_ring_late` leaves a `blocked` head alone (G2), skips when the Validator inbox already holds an item
  whose `ref` is that result (so no second fetch or `gh` read), and otherwise proves the PR and calls
  `_ring`. The item id is the same `runner:build-result:<record.id>`; the two logs are separate.
- **Final save.** `session_end_fields` and `session_end_request_id` moved to
  `shared/domain/rules/session_end.py`; the tick's `_end` and `ConfirmFinalSaveUseCase` share the key
  `runner:session:<session_id>:end:<marker>` and the field set. A Dev Agent's save outside a stop appends
  `session.ended` `story-end` with `final_save: true`; the later `window-closed` tick finds the record by
  request id, answers it, and resumes nothing. Any other Role, and any bad registry or record read, writes
  nothing and logs.
- **Wiring.** `runner_app.build_runner` passes `github`, `app_token` and `config_repository` to
  `ReadBuildResultUseCase`, and `sessions.registry` to `ConfirmFinalSaveUseCase`.
- **Validator start.** No code change: `set_run_state_usecase.py:404` records the SHA on the `validating`
  move, and `_review` refuses `CF304` at a SHA the Validator did not name.
- **No new `inbox.item` value** (Epic 9 Q1): the Validator reads the existing `build-result` item.

## Verification

Branch `feat/9-3-build-result-waits`, from `main` at `074e9df`, head at the commit below. The baseline is
`f998d7c` (the approved clause 8 `[timeouts]` schema).

**Red before the fix.** The first test ran against the use case with the PR proof disabled, which is the
old "write a result for any `in-review` outcome" behaviour, and failed:

```text
>       assert (case.results(), case.bus.commands, answer.to_data()) == ([], [], {})
E       AssertionError: assert ([Record(id='...ry-end')], {}) == ([], [], {})
E         At index 0 diff: [Record(... kind='run.build-result', request_id='runner:build:4-5:3f9a1c2b7d4e:0', fields=...status': 'in-review'...)] != []
FAILED ...::test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head
1 failed in 0.19s
```

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6054 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Targeted suites: `test_read_build_result_usecase.py`, `test_build_result.py`,
`test_confirm_final_save_usecase.py`, `test_load_config.py` — 133 passed before the full run.

**AC result:**

| AC | Result |
| --- | --- |
| 9.3-1 | PASS — no result, no stop, no item while the PR is absent; unit-proved |
| 9.3-2 | PASS — one `in-review` result at HEAD, `story-end`, DM and Validator items and wakes |
| 9.3-3 | PASS — `blocked` with `no PR at <head>` after 15 minutes; still waiting at 14 |
| 9.3-4 | PASS — the three pre-build statuses write nothing, whatever HEAD does |
| 9.3-5 | PASS — a late PR rings each Agent once; a `blocked` head rings no Validator |
| 9.3-6 | PASS — final save writes `story-end` with the tick's key; the window-closed write is refused |
| 9.3-7 | PASS — existing `building → validating` and `CF304` tests; no code change |

**UAT:** `TC-9.3-01` is **NOT RUN**, not BLOCKED. The case applies and a harness exists. It runs only in
a live court on `factory-lab` (build → validate with no manual nudge), and that run is not scheduled for
this Story: a court costs 2+ hours and real subscription tokens, the 9.3 runtime must be on the product's
`origin/main`, a clean journey also needs Stories 9.6, 9.4 and 9.1, and the guest Claude auth is
unverified this session. No court was run and no VM was started for this Story.

**Not proven:** a real `gh` and `git fetch` round trip, a real court's timing around the PR, and the
restart behaviour of G1. The fakes prove the decisions, not those calls.

## Review Triage Log

| Finding | Verdict | Evidence |
| --- | --- | --- |
| — | — | Empty until the first review pass. |
