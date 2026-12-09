# Story 9.21 — edge-case review (round 2)

Commit under review: `0d48ca79` (`2f14f683` holds the round-2 code). Read-only copy:
`git archive 0d48ca79` into `$TMPDIR/celestia-review-edge-9-21-r2/`; probes there. No VM, no UAT run,
no planning edit, no product edit, nothing left running.

Lens: forgotten corner cases in this round. Scope: the round-2 hunks — the `plan:` window (`min`),
`PLAN_SUBJECTS`, the reconcile park, the park guards, the resume outcome mark, the runner sweep entry,
and the call sites those hunks reach.

**Verdict: FAIL.** 1 high, 2 medium, 4 low. AC 5 can stay silent across a Factory restart (E1). The
A4 store-fault guard does not cover the claim-log read (E2), and a failed DM notice loses the park's
ring until the 30-minute parked row (E3).

## Findings

### E1 (high) — the `plan:` row opens at the first-ever PO start, not the current Factory start

- Location: `runtime/celestia/shared/domain/rules/obligations.py:485`
  ```python
  opened_at, opened = min(starts, key=lambda pair: pair[0])
  ```
  with `_plan_settled(records_by_log, opened_at)` at `:486` and the old push/decision check at
  `:512-513`.
- Input: two Factory runs over one persistent `.factory`. The PO starts at `T1` in run 1 and at `T2`
  in run 2; `sessions.jsonl` holds both. A `plan/` branch was pushed at `T1 + 1 h` in run 1. Run 2
  starts with no `factory-plan.yaml` at `origin/staging` (`plan_present=False`).
- Failure: `min` picks `T1`, so `_plan_settled` sees the run-1 push (`>= T1`) and returns `True` for
  the rest of the product's life. No `plan:` row, no ring: AC 5's silence returns. The other
  direction is also wrong: with no push ever, run 2 opens the row at `T1`, so the deadline is
  already past and the PO is rung at once, not `plan_wait_min` after the current start.
  The session log is not reset by `celestia start`: `StartFactoryUseCase._last_session_id` reads the
  newest `session.started` to resume after `control.stop` deleted the registry
  (`runtime/celestia/modules/control/usecases/start_factory_usecase.py:529-567`), so an old start and
  an old push both remain.
- Proof: `test_probe_an_old_start_from_a_previous_factory_run_is_the_anchor` and
  `test_probe_a_plan_push_in_the_previous_run_suppresses_the_current_run_row` both pass against the
  code: the row's deadline is `T1 + 15 min`, and the old push yields `rows == ()`.
- Test: none. `test_should_open_the_plan_row_at_the_oldest_po_session_when_the_po_restarted`
  (`shared/domain/rules/test_obligations.py:532`) pins two starts inside **one** run only.
- Fix: pass the current Factory start to `open_obligations` (the `control.start` time, or a new
  start record) and take the oldest start **at or after** it. That keeps A1's intent (a resume must
  not move the window) and restores the design's "since the Factory start" boundary. The spec's
  settled decision 1 ("newest") is stale either way.

### E2 (medium) — a store read fault on the claim or notice log aborts the park path

- Locations:
  - `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:153`
    `if self._records.find_by_request_id(path, move.request_id) is None:` and `:173` for the DM
    inbox; also `:101` `records = self._records.records(path)` in the per-Story loop.
  - `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:241` (park move) and `:259`
    (DM notice).
- Input: the claim record landed, then `find_by_request_id("runs/<story>/state.jsonl", …)` raises
  `OSError` or `FactoryError` (the same store fault A4 guards for `append`).
- Failure: the read is outside the `try` that guards the append. In `ReconcileRunsUseCase` the
  exception leaves `_park_refused`, leaves `execute`, and skips `_replay()` and every later Story in
  the pass. In `SetRunStateUseCase` it leaves `_dispatch` and `execute`, so `agent.run.set` answers
  an error for a claim that is already a fact; a retry with the same request id answers from
  `_answer_again` and never dispatches again. A4's "leave the run claimed for the retry" holds only
  for a write fault, not a read fault.
- Proof: `test_probe_reconcile_aborts_the_pass_when_the_claim_lookup_fails` and
  `test_probe_reconcile_stops_every_later_story_when_one_claim_lookup_fails` show the `OSError`
  escape and the second Story not dispatched;
  `test_probe_the_claim_request_raises_when_its_park_lookup_fails` shows the claim kept and
  `execute` raising.
- Test: none. `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails`
  (`story/usecases/test_set_run_state_usecase.py:543`) faults the append only.
- Fix: wrap each read like the append: `try: already = find(...) except (FactoryError, OSError) as e:
  logger.warning(...); return`. Treat a fault as "cannot decide", leave the claim, and let the next
  reconcile retry. The notice read must be covered by E3's ordering fix.

### E3 (medium) — a park whose DM notice append fails loses the only ring

- Location: `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:255-268` and
  `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:169-181`.
- Input: the park move append succeeds; the DM inbox append then raises `FactoryError`/`OSError`.
- Failure: `_ring_park` logs and returns. The run is now `parked`, so the next reconcile skips it
  and a replay of the claim answers from `_answer_again`; nothing retries the notice. The DM learns
  only from the parked run's own obligation at `parked_wait_min` (30 min, `config.py:47`), and that
  ring says "move the run on", not the holder's name. AC 2 asks the runner to ring the DM when it
  parks; the A4 triage asked both park appends to leave the run claimed on a fault, which the
  current move-then-notice order cannot do for the notice.
- Proof: `test_probe_the_park_is_lost_when_the_dm_notice_append_fails` passes: one park record in
  the state log, zero DM items. A wake failure is handled by the re-wake tick
  (`clocks/usecases/rewake_inboxes_usecase.py:32-46`); an append failure is not.
- Test: none.
- Fix: write the keyed DM notice (and its wake) **before** the park move, or on a notice fault write
  a health problem and re-ring from the parked row. With notice-first, a failed move leaves the
  claim, the next reconcile re-dispatches and re-parks, and `_ring_park` finds the notice and skips
  the duplicate. The re-wake tick delivers a written notice whose wake failed.

### E4 (low) — the runner's park is a run-state change that writes no cost reading

- Location: `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:219-250` and
  `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:133-166`.
- Input: any refused claim; the park move is appended directly, not through `execute`, so `_cost`
  (`:188-198`) never runs for it.
- Failure: AD-13 says the runner takes each session's reading at every run-state change
  (`ARCHITECTURE-SPINE.md:385`); the normal DM park path does (`test_should_send_the_park_when_the_parked_move_is_written`).
  The runner park skips one reading, so the next move's cumulative reading carries the delta. The
  ledger's attribution, not its total, is wrong.
- Test: none.
- Fix: send `RecordRunCostCommand(story_id, "parked", move.request_id)` after the park record, keyed
  by the move, as `_cost` does. Low because the next reading absorbs the delta.

### E5 (low) — a PO `session.started` with no readable time is dropped in silence

- Location: `runtime/celestia/shared/domain/rules/obligations.py:481`
  `if record.kind == "session.started" and (moment := _moment(record.time)) is not None`.
- Input: the PO's log holds one `session.started` whose `time` is `null`, `""`, or not ISO text (a
  hand edit, a legacy line).
- Failure: no warning, no row. If it is the only start, the plan row never opens and the PO is
  never rung, which is the N6 silence this Story closes. One bad start beside a good one is handled
  (the good start opens the row).
- Test: none. Probes: `test_probe_a_start_with_no_timestamp_opens_no_row`,
  `test_probe_a_start_with_no_timestamp_does_not_hide_a_good_start`.
- Fix: `logger.warning("%s: a session.started has no readable time; no plan row", path)` before the
  skip, as `_building_rows` does for a push without a time.

### E6 (low) — the request comment contradicts A3

- Location: `runtime/celestia/modules/sessions/models/requests/register_session_start_request.py:9`
  `# A new or resumed process starts a new turn, so its registry entry holds no last-stop or outcome.`
- Input: a `resume` report.
- Failure: A3 keeps `last_outcome_at` on a resume
  (`register_session_start_usecase.py:103-105`), so the comment is false for the outcome half. A
  reader changing the next hook may clear the mark again.
- Test: the behavior is pinned; the comment is not.
- Fix: say the turn resets, and the outcome mark survives a resume and is cleared by `/clear`.

### E7 (low) — no negative test that another decision subject leaves the plan row open

- Location: `runtime/celestia/shared/domain/rules/obligations.py:512-513`
  `if record.kind == DECISION and record.fields.get("subject") in PLAN_SUBJECTS:`.
- Input: a `decision.recorded` with `subject: silver-pr`, `escalation`, or `blueprint-reading` after
  the PO start; `open_obligations(..., plan_present=False)`.
- Failure: none today; the row stays open. A later edit to `subject is not None` or a prefix match
  would settle the plan row on an unrelated answer, and no test fails.
- Test: none. Probes: `test_probe_a_silver_pr_decision_does_not_settle_the_plan_row`.
- Fix: add one case per non-plan subject to `test_obligations.py`, beside
  `test_should_settle_the_plan_row_when_a_new_epic_decision_is_recorded`.

## Hunted cases

| # | Input | Result | Test |
| --- | --- | --- | --- |
| 1 | a PO `session.started` with no timestamp | **E5**: skipped in silence; if it is the only start, no row | none (probes) |
| 2 | two starts in the same second | handled: one row; `min` picks the first in log order; same deadline | none (probe) |
| 3 | a resume before any answer | handled: turn reset, `last_outcome_at` stays `None`; no mark is minted | product pins the mark-after-answer case; probe pins `None` |
| 4 | a store fault on the claim record itself | **E2**: a lookup/read fault after the claim aborts the reconcile pass or errors the claim request | none (probes) |
| 5 | a park whose DM ring append fails | **E3**: park written, no notice; the next pass skips the parked run | none (probe) |
| 6 | a reconcile pass that refuses twice | handled: the second pass reads `parked` and does not dispatch; a failed park append retries on the next pass | `test_should_dispatch_nothing_when_the_story_is_past_claimed`; probes for the retry |
| 7 | `new-epic` with different casing (`New-Epic`) | handled: the rule matches only the canonical enum; the writer's `P_DECISION` enum refuses the value, so a hand-edited record only fails to settle | none (schema + probe) |
| 8 | a `decision.recorded` for another subject | handled: the row stays open; **E7** is the missing negative test | none (probe) |
| 9 | a git read that returns an empty tree (`ls_tree` → `()`) | handled: `plan_present=False`, the row opens | `test_should_open_the_plan_row_when_the_staging_tree_holds_no_plan` |
| 10 | the plan row when the PO's log is empty | handled: no start, no owner, no row | `test_should_open_no_plan_row_when_no_po_session_started` |

Extra checked: a lost park write retried on the next reconcile
(`test_probe_a_lost_park_write_is_parked_on_the_next_reconcile_pass`); the DM wake failure recovered
by `RewakeInboxesUseCase`; the store fault on the *claim append* itself (no claim, no dispatch —
correct); the readable-time filter keeps a good start beside a bad one.

## Evidence

Read at `0d48ca79` from `$TMPDIR/celestia-review-edge-9-21-r2/` (`git archive`, not the working
tree). Product tests, in this order:

1. `pytest -q shared/domain/rules/test_obligations.py delivery/usecases/test_reconcile_runs_usecase.py
   story/usecases/test_set_run_state_usecase.py sessions/usecases/test_register_session_start_usecase.py`
   → `205 passed`.
2. `pytest -q clocks/usecases/test_sweep_obligations_usecase.py
   sessions/commands/handlers/test_launch_session_handler.py
   delivery/commands/handlers/test_dispatch_story_handler.py shared/domain/entities/test_run.py`
   → `145 passed`.
3. Probes: `shared/domain/rules/test_probe_edge_9_21_r2.py` → `7 passed`;
   `delivery/usecases/test_probe_edge_9_21_r2.py` → `6 passed`;
   `sessions/usecases/test_probe_edge_9_21_r2.py` → `1 passed`.

Not re-run here: the four full gates (the report's claim at `2f14f683`), UAT `TC-9.21-01` (no VM in
this review, per the task), and the live court. No product code was changed; the probes live only in
the scratch copy.
