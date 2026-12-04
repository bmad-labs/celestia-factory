---
id: '9.3'
title: 'The build-result waits for the PR and wakes the App Validator'
status: 'done'
epic: '9'
review_loop_iteration: 4
baseline_commit: 'f998d7c'
deferred:
  - summary: 'The wait for `build_pr_wait_min` starts at the first sighting in the use case memory, so a runner restart restarts the wait (Story 9.3 G1, triage T14). The planned clean fix is a `GitApi.commit_time` row carrying the spec flip time.'
    owner: '9.13'
  - summary: 'A chain of crashed Dev attempts, each shorter than `build_pr_wait_min`, never writes a verdict and nothing counts the chain; the reconcile path has no attempt budget (triage L4). A crash loop is a reconcile/health defect, not the PR wait.'
    owner: '9.5 / reconcile follow-up'
  - summary: 'A recorded `blocked` head is not rung to the App Validator when its PR appears: a blocked build is not reviewable, and the DM item names the reason (Story 9.3 G2, triage T15). This is the accepted reading of SPEC J19.'
    owner: '9.3, accepted'
  - summary: 'A `setup/` branch PR is not proved, because `branch_is_ours` accepts only `story/<id>-`; setup Stories and their branch take their own PR rule (triage T16).'
    owner: '9.4'
  - summary: 'The App Validator may have no live session when the build-result wake arrives; the wake is logged and the result stands. The stuck-Agent health row is 9.5’s (triage T17).'
    owner: '9.5'
  - summary: '`busy_no_progress_min` has no reader yet; 9.5 reads it. `metric_reading_stale_min` keeps its current constant until a Story reads it (triage T18).'
    owner: '9.5 / later Story'
  - summary: 'A failed `git fetch` or `gh` read while proving the PR is "not proved": the read keeps waiting and writes no result (T7), and a fault leaves the wait clock running; a later successful read with no PR writes `blocked` after the window (G2).'
    owner: '9.3 follow-up'
  - summary: '`runtime/config/factory.toml` holds no `[timeouts]` table, so every install uses RD-1 defaults (5/15/5) until a User writes the table; the schema and `FactorySettings` accept it.'
    owner: '9.3 follow-up'
  - summary: 'A wrong branch is not blamed on the PR: a worktree on another Story branch waits, then writes `blocked: no PR at <head>`; the branch rules and their own reason are Story 9.4''s (triage F8).'
    owner: '9.4'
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
| 1 | `modules/delivery/usecases/test_read_build_result_usecase.py` — `test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head` (hook then loop); `test_should_do_no_network_call_on_the_stop_hook_when_the_spec_is_in_review`; `test_should_write_no_result_when_the_remote_branch_lags_head_even_with_an_open_pr` |
| 2 | `test_should_write_the_result_end_the_session_and_wake_the_dm_and_the_validator_when_the_branch_and_pr_hold_head`; `test_should_wake_the_dm_and_end_the_dev_agent_when_the_result_is_written`; `test_should_stop_the_live_dev_agent_again_when_the_result_already_exists` (a lost stop is retried); `test_should_stop_the_live_dev_agent_again_when_the_run_left_building` |
| 3 | `test_should_write_a_blocked_result_naming_the_head_when_build_pr_wait_min_passes_with_no_pr`; `test_should_use_build_pr_wait_min_when_the_config_sets_two_minutes`; `test_should_write_nothing_when_the_wait_has_not_passed_at_a_second_read`; `test_should_keep_waiting_and_write_nothing_when_the_pr_read_fails`; `test_should_write_the_blocked_result_when_a_read_fault_spans_the_wait_and_a_clean_read_finds_no_pr`; `test_should_write_the_result_when_a_read_fault_clears_and_the_pr_holds_head`; `test_should_write_the_blocked_result_when_the_wait_runs_out_after_a_read_fault`; `test_should_restart_the_wait_when_the_spec_leaves_in_review_within_one_attempt`; `test_should_wait_again_at_a_new_head_when_a_previous_head_waited`; `test_should_wait_again_when_a_new_attempt_starts_at_the_same_head`; `test_should_wait_its_own_window_when_a_new_session_takes_over_at_the_same_head`; `test_should_not_carry_evidence_from_a_dead_session_into_the_next_attempt`; `shared/domain/rules/test_build_result.py` — `test_should_answer_the_wait_state_when_an_in_review_head_has_no_pr` |
| 4 | `test_should_write_nothing_when_the_turn_ends_with_the_spec_short_of_a_verdict` (three statuses); `test_should_write_nothing_when_the_flip_is_not_committed_and_the_spec_is_still_in_progress`; `test_should_answer_the_row_outcome_when_the_facts_are_read` rows for the three statuses |
| 5 | `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head` (two passes; item and wake counts); `test_should_not_ring_the_validator_when_the_recorded_head_is_blocked`; `test_should_answer_the_recorded_result_when_this_attempt_names_the_head` |
| 6 | `modules/sessions/usecases/test_confirm_final_save_usecase.py` — `test_should_record_story_end_when_a_dev_session_saves_with_no_stop_in_progress`; `test_should_write_no_end_when_the_save_names_another_session_of_the_same_agent`; `test_should_keep_the_first_save_when_the_same_session_saves_twice`; `test_should_write_no_end_when_a_stop_starts_before_the_write`; `test_should_write_no_end_when_a_non_dev_session_saves_with_no_stop`; `test_should_keep_the_stop_save_when_a_dev_session_saves_inside_a_stop`; `test_refresh_session_status_usecase.py` — `test_should_keep_the_story_end_when_the_window_closed_tick_follows_a_final_save` |
| 7 | `modules/story/usecases/test_set_run_state_usecase.py:1097` proves the `building → validating` move writes the SHA and Lab; `:912-1000` prove `reviewing` refuses `CF304` at an unvalidated SHA. Code already built; no change this Story. |
| T6, T12 | `test_should_write_no_result_when_the_branch_holds_head_and_the_pr_names_another`; `test_should_write_no_result_when_the_pr_is_closed_at_head`; `test_should_write_no_result_when_the_worktree_is_on_another_story_branch` |
| T8 | `test_should_move_the_run_evidence_out_of_the_worktree_when_the_result_is_read` (the hook moves, the loop writes the paths); `test_should_carry_evidence_moved_at_an_earlier_head_when_the_result_lands_at_a_later_head` |
| config | `shared/config/test_load_config.py` — `test_should_read_the_timeouts_table_when_factory_toml_holds_one`; `test_should_keep_rd_1_defaults_when_factory_toml_holds_no_timeouts_table` |

## Implementation Notes

- **Verdict gate.** `build_outcome` keeps its order of checks. The `head == baseline` shortcut is gone; a
  spec at `draft`, `ready-for-dev` or `in-progress` returns `None` even when HEAD moved past the claim, so
  a background subagent's turn writes nothing. `blocked`, a missing spec, a missing HEAD and an unreadable
  status still write their reasons.
- **Hook and loop.** `ReadBuildResultUseCase.execute` (the `Stop` hook) reads only local facts and writes a
  `blocked` verdict with its DM ring and its `story-end` stop; an `in-review` outcome returns `None` there
  and touches no network, because `hooks.md:14` budgets `Stop` at 2 s. `execute_loop`/`_pass` proves the
  PR, writes the `in-review` result, rings, and stops the session. The loop also re-issues the `story-end`
  stop for any run with a live Dev session and a result at `HEAD`, before its run-state check, so a lost
  stop is retried even after the DM moved the run on (T2).
- **PR proof.** `_pr_at_head` reads `current_branch`, refuses a branch outside `story/<id>-`, fetches once,
  compares `origin/<branch>` with `head`, then `find_pr(branch)` and `read_pr(number)`. It answers True
  only when the PR is `OPEN` and its head is `head` (T6, T12), False when a successful read finds no such
  PR, and None on a `FactoryError`, so a read fault keeps waiting and never writes a false `no PR` (T7).
- **Wait.** `pr_wait_outcome(outcome, pr_at_head, first_seen_at, now, wait_min, head)` grew the `head`
  argument over the plan's five, because the `blocked` reason names the SHA. `_first_seen` is keyed by the
  Dev session that owns the attempt. The hook passes its own `session_id`; the loop reads the newest
  `session.started` for `f"{lab_id}-dev"` from that Agent's `sessions` log and falls back to the Lab loop
  count only when no launch record exists (G1). The entry is dropped when the attempt writes its result,
  leaves `in-review`, or ends before a verdict, so a re-dispatch at the same HEAD waits its own time (T3,
  F1, G3). A read fault writes nothing and leaves the clock running, so a lasting outage still ends in
  `blocked` at the next successful read that finds no PR (T7, G2). `build_pr_wait_min` is read through
  `ConfigRepository.load().factory.timeouts.build_pr_wait_min`; the typed `TimeoutSettings` holds RD-1's
  5/15/5 defaults.
- **Ring.** `_ring(story_id, lab_id, record, outcome)` keeps the DM item and wake unchanged, and for an
  `in-review` result writes one more `build-result` item to `f"{lab_id}-validator"` with `ref` the result id
  and a summary naming `head[:12]`, then wakes it. A failed wake logs; the written item stays.
- **Late ring.** `result_for_head(records, head)` answers the current attempt's last result naming the head.
  `_ring_late` leaves a `blocked` head alone (G2), skips when the Validator inbox already holds an item
  whose `ref` is that result (so no second fetch or `gh` read), and otherwise proves the PR and calls
  `_ring`. The item id is the same `runner:build-result:<record.id>`; the two logs are separate.
- **Evidence.** The hook moves run evidence out of the worktree before the verdict and remembers the paths
  per Dev session; every read merges its own moved paths into that session's list, and the loop pass that
  writes the result carries the whole list, so a commit made after the move never loses the paths (T8, F2).
  A new session never inherits an earlier one's paths (G1), and the entry is dropped once the result is
  written.
- **Final save.** `session_end_fields` and `session_end_request_id` moved to
  `shared/domain/rules/session_end.py`; the tick's `_end` and `ConfirmFinalSaveUseCase` share the key
  `runner:session:<session_id>:end:<marker>` and the field set. A Dev Agent's save outside a stop appends
  `session.ended` `story-end` with `final_save: true`. The request carries the caller's `session_id`, so a
  stale save never ends another launch of the same agent id (T9), and the stop state is re-read just before
  the write, so a stop that started mid-call wins (T10). The later `window-closed` tick finds the record by
  request id, answers it, and resumes nothing.
- **Wiring.** `runner_app.build_runner` passes `github`, `app_token` and `config_repository` to
  `ReadBuildResultUseCase`, and `sessions.registry` to `ConfirmFinalSaveUseCase`.
- **Validator start.** No code change: `set_run_state_usecase.py:404` records the SHA on the `validating`
  move, and `_review` refuses `CF304` at a SHA the Validator did not name.
- **No new `inbox.item` value** (Epic 9 Q1): the Validator reads the existing `build-result` item.

## Verification

Branch `feat/9-3-build-result-waits`, from `main` at `074e9df`, base `f998d7c`; reviewed head
`b1a51a9`. The baseline is `f998d7c` (the approved clause 8 `[timeouts]` schema).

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
| 3 | `pytest` | **6081 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Targeted suites: `test_read_build_result_usecase.py`, `test_build_result.py`,
`test_confirm_final_save_usecase.py`, `test_load_config.py` — 143 passed at `e638799`, 149 with the
round-2 tests.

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

**UAT:** two live court runs on `factory-lab`.

- `tests/uat/run/2026-12-04-01/` — **FAIL**. The result, the PR-at-head proof, the Validator ring and the
  `validating` move passed. The Dev's `session.ended` read `window-closed` with `final_save: false`
  instead of `story-end` (J12). Root cause: `RefreshSessionStatusUseCase` ran after `advance_stop` and
  wrote the natural end inside the 10 s grace, winning the request id. Fix `8316d74` defers the tick to
  any session-mode stop step. The DM-summary clause was a case defect; `TC-9.3-01` now checks `ref` and
  status only.
- `tests/uat/run/2026-12-05-01/` — **PASS**. `session.ended` is `story-end` with `final_save: true`; the
  DM item carries the result `ref` and status; the Validator item carries the same `ref` and the SHA; the
  run reaches `validating` at that SHA and no `reviewing` record exists.

Two findings stay open: the Validator's own wake reached no rung and it acted on the DM's message (9.5
owns the health row); and the Story PR pre-existed at another head, so the PR-open step was not the
observable — the push moved the head and the result followed it. `BLOCKED` stays for a case the agent
cannot drive at all (a battery row in a VM with no battery, a sleep row the guest refuses, a TCC prompt).

**Not proven:** a real `gh` and `git fetch` round trip, a real court's timing around the PR, and the
restart behaviour of G1. The fakes prove the decisions, not those calls.

**Fix round 1** (`triage-9-3-r1.md`): T1–T12 fixed, T13 leader-owned, T14–T18 recorded in the deferred
list. T1 splits the hook (local facts only) from the loop (PR proof and stop); T2 retries a lost stop; T3
keys the wait by `(story_id, head)`; T4 asserts item and wake counts after two passes; T5 runs the tick
after the final save; T6 requires `OPEN`; T7 separates "not proved" from "absent"; T8 carries moved
evidence to the writing pass; T9 matches the registered session id; T10 re-reads the stop at write time;
T11 proves a 2-minute setting; T12 proves a PR at another head writes nothing.

**Fix round 1 gates:** ruff format 1137 files; ruff check clean; pytest **6065 passed**; node 36 pass,
0 fail. The targeted suites (`test_read_build_result_usecase.py` 49, `test_confirm_final_save_usecase.py`
and `test_refresh_session_status_usecase.py` 47) were green before the full run.

**Fix round 2** (`triage-9-3-r2.md`, F1–F9): F1 keys the wait by the attempt and clears it when the
attempt ends; F2 keys the evidence by the attempt and merges it across heads; F3 moves the wait's first
sighting to now on a proof fault; F4 retries the `story-end` stop before the run-state check; F5 corrects
the two stale docstrings; F6 adds the another-branch test; F7 is the head and count above. F8 is refused
and deferred to 9.4; F9 is applied by clause C10 at `079ffba`; both reasons are in
`report-build-9-3.md`.

**Fix round 2 gates:** ruff format 1137 files; ruff check clean; pytest **6071 passed**; node 36 pass,
0 fail. Targeted suites: `test_read_build_result_usecase.py` 55, `test_build_result.py` 39,
`test_confirm_final_save_usecase.py` 15, `test_load_config.py` 40 — 149 together.

**Fix round 3** (`triage-9-3-r3.md`, G1–G8): G1 keys the wait and the evidence by the Dev session that
owns the attempt, read from its `session.started` log, with the Lab loop count only as a fallback; the
hook passes its own `session_id`. G2 makes a proof fault write nothing and leave the wait clock running, so
a lasting outage still ends in `blocked` at the next successful read. G3 adds the wait-reset test. G4
names the reviewed head and the gate counts. G5 adds the deferred row for F8 with owner `9.4`. G6 marks F9
applied by C10. G7 corrects the test module docstring. G8 records the UAT vocabulary: `NOT RUN` for a
drivable but unscheduled court, `BLOCKED` only for a case the agent cannot drive.

**Fix round 3 gates:** ruff format 1137 files; ruff check clean; pytest **6075 passed**; node 36 pass,
0 fail. Targeted suites: `test_read_build_result_usecase.py` 59, `test_build_result.py` 39,
`test_confirm_final_save_usecase.py` 15, `test_load_config.py` 40 — 153 together.

**Fix round 4** (`triage-9-3-r4.md`, H1–H3 and L1): H1 measures the PR wait in awake time through the
injected `ClockApi`, so a Mac sleep never expires it. H2 keeps only this Story's `session.started` records
when the loop names the attempt. H3 starts the clock before the proof, so a fault at the first read still
starts the wait. L1 drops a Story's wait and evidence keys when the run leaves `building`, or keeps only
the newest attempt when a newer session appears. L2–L4 stay accepted.

**Fix round 4 gates:** ruff format 1137 files; ruff check clean; pytest **6081 passed**; node 36 pass,
0 fail. Targeted suites: `test_read_build_result_usecase.py` 65, `test_build_result.py` 39 — 104 together.

## Review Triage Log

| Finding | Verdict | Evidence |
| --- | --- | --- |
| — | — | Empty until the first review pass. |
