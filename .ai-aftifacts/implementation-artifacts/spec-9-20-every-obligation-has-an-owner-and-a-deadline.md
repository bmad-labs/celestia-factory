---
id: '9.20'
title: 'Every obligation has an owner and a deadline'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: '91952ac2'
deferred: []
---

# 9.20 Every obligation has an owner and a deadline

Source: `epics.md:2676-2702`. Requirements: FR-17, FR-27, AD-26. Capability: CAP-20
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:230-239`). Spine AD-26
(`ARCHITECTURE-SPINE.md:610-621`). Design: `designs/09-story-pipeline/obligations.md` (the obligation table
`:19-25`, outcomes `:30-40`, sweep `:56-69`, settings `:71-76`), records `obligation.overdue`
(`designs/02-factory-records/obligation.overdue.md`) and `turn.ended`, health check `obligation-overdue`
(`P_HEALTH.schema.json`). Findings R10, R12, R21 (`tests/uat/run/2026-12-06-03/findings.md`). Decisions
RD-10 (replaced), RD-14, RD-15. Research: `research/technical-reliable-agent-handoffs-2026-12-06/research.md`.

As the User,
I want every open piece of work to have an owner and a deadline the runner watches,
So that a skipped step is rung again and then shown to me, whatever the Agent or the hook did (FR-17,
FR-27, AD-26).

## Story

The 2026-12-06 journey re-run stalled three times on a step nobody took, and the runner saw none of them:

- **R10.** At 02:40:45 the App Validator told the Delivery Manager "Story todo-cli.1 passes at d049ace". At
  02:41:02 the DM wrote "I'm waiting on the Review Lead's `verdict`" and sent the Review Lead nothing. The
  run stayed `validating` until the 02:54:43 digest woke the DM for another reason, and the handoff came at
  02:56:48: 16 minutes lost.
- **R21.** At 03:27:41 the fix-loop Dev pushed `2fde47a` and ended its turn. The run stayed `claimed`, no
  result was read, nobody was rung. The 03:42:07 digest did not see it. The operator typed into the DM pane
  at 03:51:18.
- **R12.** The digests at 02:54, 03:10, 03:26 and 03:42 (`evidence/final/health.jsonl`) named only
  `staging-failing` and `board:sync`. The digest checks only shapes someone listed: `stuck-lab`,
  `stale-claim`, `hung-session` and the others in `shared/domain/rules/health_digest.py:31-39`.

The research found that the guarantee must live outside the Agent session: a `Stop` hook fails open on a
timeout, an error, a user interrupt and an API error [1], and a known Claude Code stall fires no `Stop` at
all [7]. The pattern that fits append-only records is a deadline ledger: an opening record adds a row, every
settling record removes it, and a sweep acts on overdue rows [18][19]. AD-26 makes this the Factory's
guarantee. Agents still choose the next step; the sweep only rings the owner again and then makes the miss
visible.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | the records of a court | each runner loop derives the open obligations of `obligations.md` (inbox items and live run states), each with an owner, a deadline and its settling records, and a restart rebuilds the same rows | `epics.md:2685-2688` |
| 2 | an overdue obligation | the runner rings its owner again up to `rering_cap`, then raises one `obligation-overdue` health problem (its item to the Delivery Manager, or to the Operations Director when the DM owns the obligation), then opens one Escalation `escalate_after_min` after the deadline, writing `obligation.overdue` for each action | `epics.md:2690-2693` |
| 3 | a settling record that arrives after the deadline | the obligation closes and the runner writes no further ring, problem or Escalation for it | `epics.md:2695-2696` |
| 4 | `turn.ended` `next: unsettled` | every obligation the session owns is overdue at once | `epics.md:2698-2699` |
| 5 | the R10 evidence of 2026-12-06 (a validation pass and no next step from the DM) | the DM is rung again within `review_wait_min` with no operator step | `epics.md:2701-2702` |

## Implementation Notes

### Layers

- **Pure rule** `shared/domain/rules/obligations.py` (standard library and domain types only, D18). Two
  functions:
  - `open_obligations(records_by_log, sessions, settings, now) -> tuple[Obligation, ...]` derives the rows.
  - `overdue_actions(obligations, done_actions, settings, now) -> tuple[Action, ...]` decides what to do with
    each overdue row, given the `obligation.overdue` records already written.
  
  The value objects `Obligation` (`key`, `owner`, `opened_by`, `opened_at`, `deadline`, `story_id`,
  `settled_by`) and `Action` (`key`, `kind: rering|health|escalation`, `attempt`) go in
  `shared/domain/entities/obligation.py`.
- **Use case** `modules/clocks/usecases/sweep_obligations_usecase.py` `SweepObligationsUseCase`: reads the
  records, calls the rule, and for each action writes `obligation.overdue` plus its effect (an inbox item and
  a wake, a health item, or an Escalation). It returns `ClockResponse` (`modules.md` row added in the
  correct-course).
- **Timer.** Add one `loop` entry in `modules/clocks/clocks_module.py:35-42`. The current block is:

  ```python
  "loop": {
      "clocks.advance-help": lambda: advance_help.execute(AdvanceHelpClocksRequest()),
      ...
      "clocks.archive-stale-health": lambda: archive_stale_health.execute(ArchiveStaleHealthRequest()),
  },
  ```

  Add `"clocks.sweep-obligations": lambda: sweep_obligations.execute(SweepObligationsRequest())` and a
  `sweep_obligations` parameter to `timer_entries` (`:25-31`). Wire it in `apps/runner_app.py`, which is the
  composition root.

### AC 1: derive the rows

- **Item rows.**
  - Read each Agent's `inbox_log(agent_id)` (`shared/domain/rules/inbox.py:20`).
  - An `inbox.item` opens `item:<item id>`, owned by its `to`, with the deadline `item time +
    item_outcome_wait_min`.
  - It settles when an `inbox.acked` for that item exists and the owner wrote any outcome record (RD-14,
    `obligations.md:30-40`) after the ack. "The owner wrote" means a record whose `agent` is the owner, or a
    `channel.message` with `from` the owner.
  - Leave the unacked part to `RewakeInboxesUseCase` (`rewake_inboxes_usecase.py:38-50`), which already rings
    an idle Agent every tick (D16). A row whose item is still unacked at the deadline is overdue all the same.
  - Skip `notice` items that need no answer: an item whose `item` is `notice` or `health` settles on its ack
    alone. Write that rule in the docstring, so a stop notice never asks for an outcome.
- **Run rows.**
  - Read `runs/*/state.jsonl` (the glob is in `run_health_digest_usecase.py:67`) and `pushes.jsonl` for the
    `branch.pushed` records the building row opens on.
  - The newest `run.state-changed` of a Story opens `run:<story>:<state>:<record id>`, with the owner and
    the deadline from the table in `obligations.md:19-25`.
  - Read the owner Role from that table, not from `RUN_STATE_MOVES` (`shared/domain/entities/run.py:21-41`).
    The table names who must act next; `RUN_STATE_MOVES` names who may write a move.
  - The Lab member Roles resolve to the run's `lab_id` (`lab-<n>-dev`, `lab-<n>-validator`).
- **Two-step `validating` row.**
  - The App Validator owns it until a `holdout.result` exists for every check at the SHA. Each Validator check
    writes one record (`record_holdout_result_usecase.py:47-61`), so use "the Validator's session status is
    `idle` and at least one result names the SHA" as "all results are in".
  - Then the Delivery Manager owns it, with the deadline `last result + review_wait_min`. This is the R10 row.
- **Building row (R21).** The newest `branch.pushed` record whose `story_id` is the Story, with no
  `run.build-result` at its `sha`, opens `run:<story>:building:<push record id>`, owned by the Lab's Dev,
  with the deadline `push time + build_result_wait_min`. A newer push of the Story supersedes the row.
- **Claimed row.**
  - The deadline counts refused dispatches, not minutes. The runner logs a refused dispatch every loop
    (`dispatch_story_handler.py`, "the dispatch was refused and the next loop retries it").
  - **Do not add a record kind** for a refusal. Count consecutive refusals in memory per Story inside the
    use case, fed by the dispatch handler's result. On a restart the count starts again, which only delays the
    ring by `dispatch_refusal_loops` loops. Say so in the docstring.
- **Parked row.** Only when no open Escalation names the Story: read `escalations_from(...)` with
  `ESCALATION_LOG` (`shared/domain/rules/escalation.py`).
- **Restart.** Everything above is derived from files, so the same keys and deadlines come back after a
  restart. Only the in-memory dispatch-refusal count restarts.
- **Clock.** Deadlines use wall time from the records. "Is it overdue" uses `ClockApi.awake_since(opened_at)`
  (`shared/domain/apis/clock_api.py:18`), so a sleep of the Mac makes no row overdue (AD-12), as
  `apply_escalation_deadlines_usecase.py:42` does for Escalations.

### AC 2: the sweep

- Read `obligations.jsonl` once per loop. The actions already done for a key are its `obligation.overdue`
  records.
- **`attempt` below `rering_cap`.** Write the inbox item, then `obligation.overdue` `action: rering`, then
  send `WakeAgentCommand(owner)` (`modules/sessions/commands/wake_agent_command.py`), as `RewakeInboxesUseCase`
  does at `:45`.
  - The item is a `notice` built with `notice(...)` (`shared/domain/rules/inbox.py:25-43`). Its `ref` is the
    opening record id. Its `summary` is "Overdue: <what settles it> for <story>; decide the next step", for
    example "Overdue: a next step after todo-cli.1 passed at d049ace".
  - Space the rings one loop apart at least, with `attempt` = number of `rering` records + 1.
- **`attempt` reaches `rering_cap`, no `health` record yet.**
  - Write `obligation.overdue` `action: health`.
  - Add one `Problem(OBLIGATION_OVERDUE, key, detail)`. The new constant `OBLIGATION_OVERDUE =
    "obligation-overdue"` goes beside `HEALTH_PROBLEM` (`shared/domain/rules/health_digest.py:39`).
  - Feed it in through the per-loop Agent rows that `RunHealthDigestUseCase` already writes. Its docstring
    says the Agent rows "answer every loop" (`run_health_digest_usecase.py:76-79`).
  - **Routing (settled in the correct-course).** `digest_item` sends every digest item to the DM:
    `fields = {"to": DELIVERY_MANAGER, ...}` (`health_digest.py:416`). Keep that for every
    `obligation-overdue` row whose owner is not the DM. When the DM owns the overdue obligation, send that
    row's item `to: operations-director` instead, keyed `runner:obligation:<key>:health-item`, because the
    DM may be the stalled owner (`obligations.md`, AD-26).
- **`escalate_after_min` of awake time past the deadline, no `escalation` record yet.**
  - Write `obligation.overdue` `action: escalation`.
  - Send `OpenEscalationCommand` (`modules/help/commands/open_escalation_command.py:15-29`) with:
    - `agent_id=RUNNER`, `role=Role.OPERATIONS_DIRECTOR`, `escalation_kind=EscalationKind.RESCUE`
      (`shared/domain/enums/escalation_kind.py:8`);
    - `request_id=f"runner:obligation:{key}:escalation"`;
    - `story_id` when the row names one.
  - Follow the existing runner Escalation in `execute_request_usecase.py:607-629`. FR-17 fields:
    - `question`: "<Story> has waited <n> min for <owner display name> to <what settles it>. How should the
      Factory go on?"
    - `context`: the opening record (time, kind, summary), the rings sent, the owner's last record time.
    - `options`: ("Ring the owner again and keep waiting", "Restart the owner's session", "Park the Story").
    - `recommendation`: "Restart the owner's session: two rings got no outcome."
    - `default`: "The Story stays as it is and the runner keeps ringing once a loop."
    - `default_safe=True`.
  - The User's answer goes to the DM by `answered_by` (`shared/domain/rules/escalation.py:67-73`). That is
    acceptable, and the Escalation names the owner.
- **Idempotency.** Every write is keyed `runner:obligation:<key>:<attempt>` for a ring,
  `runner:obligation:<key>:health` and `runner:obligation:<key>:escalation`. Check them with
  `find_by_request_id` (`shared/domain/repositories/record_repository.py:34`) before the effect, so a replayed
  loop writes nothing twice. One failing owner never stops the loop: catch per row and log, as
  `rewake_inboxes_usecase.py:46-48` does.

### AC 3: a late outcome

`open_obligations` drops a settled row before `overdue_actions` runs, so a late settling record ends the
sweep with no special case. Test it: a ring, then a settling record, then two more loops write nothing.

### AC 4: `turn.ended` `unsettled`

- Read `<agent-dir>/turns.jsonl` (the `turn.ended` path).
- For an `unsettled` record newer than a row's `opened_at`, set the deadline of every row that session's
  Agent owns to the record time. Those rows are then overdue at once (RD-15).
- Story 9.19 writes the record. Until 9.19 lands, the test seeds it.

### AC 5: the R10 replay

Build a fixture from `tests/uat/run/2026-12-06-03/evidence/final/runs/todo-cli.1.state.jsonl` up to
02:40:45 and the DM inbox item of the Validator's message. With `review_wait_min` 10 and the clock at 02:51,
the sweep writes one `rering` for `run:todo-cli.1:validating:<id>` and one item to `delivery-manager`.

### Settings

Add these keys to `TimeoutSettings` (`shared/domain/entities/config.py:33-38`, today `busy_no_progress_min`,
`build_pr_wait_min`, `metric_reading_stale_min`), with the defaults of `configuration.md`:

- `item_outcome_wait_min` 10
- `review_wait_min` 10
- `build_result_wait_min` 10
- `dispatch_refusal_loops` 3
- `review_verdict_wait_min` 30
- `grade_wait_min` 10
- `parked_wait_min` 30
- `rering_cap` 2
- `escalate_after_min` 30

Add the same keys to `shared/config/schemas/factory-config.schema.json` under `timeouts` (`:107-`), to match
the design copy (`designs/06-data-modeling/factory-config.schema.json`). Also fix the runtime schema's
description, which still says "the three waits". The docstring of `TimeoutSettings` says "RD-1's three
waits" today; correct it.

### What this replaces

- Story 9.15 had planned three digest checks (`review_wait_min`, `build_result_wait_min`,
  `dispatch_refusal_loops`). They are now obligation rows here. Do not add them to `health_digest.py`.
- Keep `stuck_labs`, `stale_claims` and `hung_sessions` (`health_digest.py:68`, `:248`, `:185`). They watch
  process liveness, a different fact. Remove them in a later Story only after a run shows that the
  obligation rows cover them.
- `busy_no_progress_min` stays the Validator's first-step deadline and the `hung-session` check.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_obligations.py` — `test_should_open_an_item_obligation_for_the_recipient_when_an_inbox_item_is_written`, `test_should_settle_the_item_obligation_when_the_owner_acks_and_records_an_outcome`, `test_should_keep_the_item_obligation_open_when_the_owner_acks_and_records_nothing`, `test_should_settle_a_notice_item_on_its_ack_alone`, `test_should_give_the_validating_row_to_the_dm_when_every_result_is_in`, `test_should_open_a_building_row_when_a_pushed_head_has_no_result`, `test_should_skip_a_parked_row_when_an_escalation_names_the_story`, `test_should_derive_the_same_keys_and_deadlines_from_the_same_records` |
| 2 | `shared/domain/rules/test_obligations.py` — `test_should_ring_again_when_a_row_is_overdue_and_below_the_cap`, `test_should_raise_health_once_when_the_rings_reach_the_cap`, `test_should_escalate_once_when_escalate_after_min_passed`, `test_should_not_count_sleep_toward_a_deadline`; `modules/clocks/usecases/test_sweep_obligations_usecase.py` — `test_should_write_an_overdue_record_and_a_ring_item_for_each_rering`, `test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem`, `test_should_open_a_rescue_escalation_as_the_runner`, `test_should_write_nothing_twice_when_the_loop_replays`, `test_should_go_on_with_other_rows_when_one_ring_fails`; `modules/clocks/test_clocks_module.py` — `test_should_register_the_sweep_in_the_loop_timer`; `shared/domain/entities/test_config.py` — `test_should_load_the_obligation_waits_when_timeouts_omits_them` |
| 3 | `shared/domain/rules/test_obligations.py` — `test_should_close_the_row_when_a_settling_record_comes_after_a_ring`; `modules/clocks/usecases/test_sweep_obligations_usecase.py` — `test_should_write_no_ring_after_a_late_outcome` |
| 4 | `shared/domain/rules/test_obligations.py` — `test_should_make_every_owned_row_overdue_when_the_session_turn_ended_unsettled` |
| 5 | **First, from the run:** `modules/clocks/usecases/test_sweep_obligations_usecase.py` — `test_should_ring_the_dm_when_todo_cli_1_passed_at_d049ace_and_the_dm_recorded_no_outcome` |

## UAT

`tests/uat/testcases/TC-9.20-01-every-obligation-has-an-owner-and-a-deadline.md`.

## Verification

Built at `e657bb36` (code `e3e5c2b3`). The four gates pass: ruff format `1159 files already
formatted`; ruff check `All checks passed!`; pytest `6845 passed`; `node --test "installer/**/test_*.mjs"`
`37 passed`. The design renders pass: 44 records, 25 catalog names, 49 API methods.
`check_records_negative.py` reports `492` cases and `0` wrongly accepted; `validate_json.py` on
`02-factory-records` is `BAD 0`.

Design: the approved `branch.pushed` proposal (R1-16 wording is detail). The payload schemas
`P_OBLIGATION_OVERDUE` and `P_TURN_ENDED` dropped `additionalProperties: false`; the design's own
boundary (`02-factory-records/README.md:90-91`, `unevaluatedProperties: false`) makes that a detail
correction, recorded in `sprint-change-proposal-2026-12-07-payload-envelope-schemas.md`. The six
pre-existing `validate_json` failures are gone.

UAT:
- `tests/uat/run/2026-12-07-01` — FAIL on D1 (the sweep wrote the health-check name `obligation-overdue`
  as a record kind; the real store refused every write) and BLOCKED on D2 (`grade.readiness` request-id
  collision on a restart at the same `staging` SHA). Both are fixed at `78671b30`; D3 (the ring omitted
  the Story) was a stale runtime and is covered by the exact `todo-cli.4` test.
- `tests/uat/run/2026-12-07-02` — **scenario 4 PASS**: the full seeded item row wrote `rering` 1,
  `rering` 2, `health`, then `escalation` at deadline + 6 min, one `obligation-overdue` problem, one
  Operations Director item whose `ref` is the digest, and issue #113. The validating row on
  `todo-cli.4` wrote two `rering` records at its real deadline and the DM then settled it to
  `reviewing`; the ring summary named `todo-cli.4` once. **Scenarios 1–3 NOT RUN**: the three fixture
  Stories (`count`/`clear`/`stats`) are outside the product Blueprint's scope, so the Review Lead sent
  the PR back, the PO dropped the three Stories and the DM parked `todo-cli.4`; the harness also lost a
  quote in the holdout wait. Missing for a full local pass: three in-scope Stories and a quote-safe
  case. The final journey (RETRO-9-05) proves the validating-row health/Escalation path with real
  in-scope Stories.
- Verifier verdict: PASS. Fix reports: `report-builder-9-20-fix4.md`,
  `report-builder-9-20-uatfix.md`.
