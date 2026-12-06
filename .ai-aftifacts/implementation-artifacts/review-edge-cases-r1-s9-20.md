# Story 9.20 — Edge Cases Hunter review, round 1

- Reviewer: Edge Cases Hunter (fresh context)
- Branch: `feat/epic-9-reliability`
- Range: `42232b30...c92b45d7`; Story code `a1ab09b9`
- Method: path enumeration over the rule, the sweep, the digest, the push path, the dispatch handler and their tests. One rule-level probe in `/tmp`, removed.
- Verdict: **FAIL** — one high finding.

## Findings

### HIGH

#### H1. A ring notice opens its own obligation row, so a stalled owner makes the ledger grow without bound

- Location: `runtime/celestia/shared/domain/rules/obligations.py:145-153`, `:169-170`
- Quoted:
  ```python
              if item.kind != ITEM:
                  continue
  ...
              if _item_settled(item, acked.get(item.id), to, all_records):
                  continue
  ```
  ```python
      if item.fields.get("item") in (NOTICE, HEALTH_ITEM):
          return True
  ```
- Corner case: the sweep writes `notice` items (one per ring). `_item_rows` turns every `inbox.item` into a row, with no check that the runner wrote it. The row settles only on an ack. An owner who never reads the inbox — the exact stall AD-26 exists for — never acks. Each ring notice therefore becomes a new `item:<id>` row ten minutes later, which rings again and creates another notice.
- Consequence: the ring count is not bounded by `rering_cap`. Ring notices double every `item_outcome_wait_min` (2, 4, 8, …), and each descendant row raises its own health problem and its own Escalation `escalate_after_min` after its deadline. The User's help queue floods. AC 2 ("up to `rering_cap`, then one health problem, then one Escalation") and AC 3 ("writes no further ring … for it") both fail.
- Evidence: a probe over the shipped rule with one unacked ring notice returned `[('item:01a24c53-…', 'delivery-manager')]`. A woken owner acks it; a stalled owner does not.
- Suggested fix: do not open a row for the sweep's own reminders. Skip an item whose `request_id` starts with `OBLIGATION_KEY` (or whose `agent` is `RUNNER` and `item` is `notice`). Add a test that runs three loops ten minutes apart with no ack and asserts exactly `rering_cap` rings, one health record and one Escalation.
- Related test gap: `test_should_write_nothing_twice_when_the_loop_replays` (`test_sweep_obligations_usecase.py:370`) runs the second loop at the same wall time, so the notice it wrote is not yet overdue and cannot expose this row.

### MEDIUM

#### M1. The escalation `obligation.overdue` record is written before the Escalation opens, so a failed command is never retried

- Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:109-110`
- Quoted:
  ```python
          self._write_overdue(row, action, now)
          self._escalate(row, action, now)
  ```
- Corner case: `OpenEscalationCommand` raises (GitHub issue create fails, keychain locked, an `OSError`). The per-row `except` logs it and moves on, but the `escalation` record already exists. `overdue_actions` sees it and never emits the action again (`obligations.py:91`).
- Consequence: an overdue row that should reach the User is silently marked escalated and stays invisible forever; only the health problem remains. This contradicts AC 2's "opens one Escalation".
- Suggested fix: call `_escalate` first and write the record only on success, or on the next loop retry when the record exists but no Escalation with that `request_id` does. Add a test where the escalation command raises and the next loop retries.

#### M2. An Escalation can open before the ring cap and before the health problem

- Location: `runtime/celestia/shared/domain/rules/obligations.py:85-93`
- Quoted:
  ```python
          if len(rings) < settings.rering_cap:
              if _ring_spaced(rings, clock):
                  actions.append(Action(row.key, RERING, len(rings) + 1, deadline))
          elif not any(record.fields.get("action") == HEALTH for record in done):
              actions.append(Action(row.key, HEALTH, settings.rering_cap, deadline))
          if not any(record.fields.get("action") == ESCALATION for record in done) and _escalation_due(
              deadline, settings, clock
          ):
              actions.append(Action(row.key, ESCALATION, settings.rering_cap, deadline))
  ```
- Corner case: the first loop that sees a row whose deadline passed more than `escalate_after_min` ago — a runner restart, a runner crash while awake, or a `turn.ended unsettled` row with an old time. Rings are 0, so the pass writes one ring and one Escalation, and no health record.
- Consequence: the User gets an Escalation after one ring and before the health problem; AC 2's order ("rings up to `rering_cap`, then one health problem, then one Escalation") is not met. `escalate_after_min=0`, if a non-schema loader accepts it, makes this the normal case.
- Suggested fix: require the ring cap and the health record before appending the Escalation action (`len(rings) >= rering_cap and health_done and _escalation_due(...)`), or document that a pre-stale row escalates at once.

#### M3. A push whose record append fails leaves no `branch.pushed`, so the R21 miss is silent again

- Location: `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:58`, `:61-69`
- Quoted:
  ```python
          self._write_push(request, worktree, sha)
  ```
  ```python
      def _write_push(self, request: PushBranchRequest, worktree: Path, sha: str) -> None:
          """One `branch.pushed` per success; the store answers a repeated `request_id` with the first record."""
          path = record_source(PUSHES)
          if path is None:
  ```
- Corner case: the push succeeded on GitHub, then `record_source` returns `None` or `records.append` raises (disk full, lock timeout). The exception reaches the Agent as a tool error, but no record exists and the branch is pushed.
- Consequence: `_building_rows` has no trigger, so the building row never opens and no owner is rung — the exact failure R21 describes, now hidden behind a different error.
- Suggested fix: keep the push success authoritative. Catch the append failure, log it, and raise a visible health problem (or retry the append) so a pushed head with no ledger row is a fact the runner reports, never a silent miss. Add a test where `append` raises and the caller still reports the push.

#### M4. One unreadable Operations Director inbox suppresses every new Delivery Manager digest item

- Location: `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:373-380`
- Quoted:
  ```python
          for agent_id in (DELIVERY_MANAGER, OPERATIONS_DIRECTOR):
              try:
                  items.extend(unacked(self._records.records(inbox_log(agent_id))))
              except (FactoryError, OSError, KeyError, ValueError) as error:
                  ...
                  return None
  ```
- Corner case: the OD inbox file is corrupt or unreadable (a partial write, a permissions fault) while the DM inbox is fine.
- Consequence: `_held` returns `None`, `new_problems` treats every earlier problem as held, and no new digest item is written or woken for either Agent. The digest goes silent for an unrelated IO fault.
- Suggested fix: treat only the DM's inbox failure as "all held". Log and skip a single unreadable inbox; a missing file already returns `[]`, so only a real fault is affected.

#### M5. The building row has no run-state or time gate, so an old push opens an already-overdue row

- Location: `runtime/celestia/shared/domain/rules/obligations.py:359-368`
- Quoted:
  ```python
          state = states.get(story)
          if state is None:
              continue
  ...
          if any(record.kind == BUILD_RESULT and record.fields.get("head") == sha for record in state):
              continue
          opened_at = _moment(push.time)
          ...
          deadline = opened_at + timedelta(minutes=settings.build_result_wait_min)
  ```
- Corner case: a Story is re-claimed after an abandoned run (or a Dev pushes a late commit after `merged`). The newest `branch.pushed` for the Story is the old one; it has no `run.build-result` at its sha.
- Consequence: the row opens with a deadline in the past, so the first sweep rings the Dev and, if the push is older than `escalate_after_min`, opens an Escalation for a build that is only now being set up — a false escalation. A push before the claim has the same effect.
- Suggested fix: open the row only when the Story's newest move is `claimed` or `building`, and measure the deadline from `max(push.time, newest move time)`. Alternatively, settle the row on any later `run.state-changed` to a terminal state.

#### M6. A push with no readable `runs/<story>/state.jsonl` opens no row, silently

- Location: `runtime/celestia/shared/domain/rules/obligations.py:354-365`
- Quoted:
  ```python
          state = states.get(story)
          if state is None:
              continue
          lab_id = Run.from_records(state).lab_id
  ```
- Corner case: a `branch.pushed` exists for a Story whose state log is missing, empty or unreadable, or that has no `lab_id`.
- Consequence: no building row and no log line. The pushed head with no result is a missed obligation with no owner, which is the failure mode the Story exists to remove.
- Suggested fix: fall back to the push's own `agent` as the owner (the record names the Dev) and log the missing state, or raise a health problem. Add a test for the push-only shape.

### LOW

#### L1. An outcome written in the same millisecond as the ack never settles the item

- Location: `runtime/celestia/shared/domain/rules/obligations.py:177-180`
- Quoted:
  ```python
      return any(
          _is_outcome(record, owner) and (_at := _moment(record.time)) is not None and _at > acked_at
          for record in records
      )
  ```
- Corner case: an Agent reads its inbox (writes `inbox.acked`) and sends its `channel.message` (or writes the outcome) in the same millisecond. Records carry milliseconds, so the times are equal.
- Consequence: the row never settles, rings after `item_outcome_wait_min`, then raises a health problem and an Escalation for work that was answered.
- Suggested fix: use `>=`, or compare by record order within the same turn when the times are equal.

#### L2. The rule call runs outside the per-row guard, so one bad record time aborts the whole sweep

- Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:89`, `obligations.py:408-412`
- Quoted:
  ```python
          for action in overdue_actions(obligations, done, settings, self._clock):
  ```
  ```python
      return clock.awake_since(row.opened_at).total_seconds >= (row.deadline - row.opened_at).total_seconds()
  ```
- Corner case: a record time with no timezone (a legacy or manually written record). `_moment` parses it as naive; `AwakeDuration.between` subtracts it from the aware `now` and raises `TypeError`.
- Consequence: `overdue_actions` raises before the per-row `try`, so the whole `loop` entry fails and no row is swept — "one failing row never stops the loop" does not hold for a bad time.
- Suggested fix: skip a row whose `opened_at` or `deadline` is naive, or wrap the rule call and log one warning.

#### L3. A refused dispatch that returns `dispatched=False` clears the refusal count

- Location: `runtime/celestia/modules/delivery/commands/handlers/dispatch_story_handler.py:32-41`
- Quoted:
  ```python
          answer = self._dispatch.execute(command)
  ...
          self._refusals.dispatched(command.story_id)
  ```
- Corner case: `DispatchStoryUseCase` returns `DispatchPresenter(story_id, False)` for a `done` spec without raising. The handler treats it as a success.
- Consequence: a Story that stays `claimed` with no dispatch never reaches `dispatch_refusal_loops`, so the claimed row never rings the Delivery Manager.
- Suggested fix: call `refused` when `not answer.dispatched` and only call `dispatched` when `answer.dispatched` is true. Add the test.

#### L4. The 24-hour health TTL archives an open obligation's problem, and the sweep re-raises it with a new `since`

- Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:194-196`
- Quoted:
  ```python
          for row in obligations:
              if row.key not in health_keys:
                  continue
              self._health.add(f"{OBLIGATION_KEY}{row.key}", self._health_detail(row), now)
  ```
- Corner case: an obligation stays open longer than `HEALTH_PROBLEM_TTL_HOURS` (24). `ArchiveStaleHealthUseCase` runs after the sweep in the same loop; `add` preserves `since` only while the key exists.
- Consequence: the problem is archived, then re-added next loop with `since = now`. Its onset and age reset daily, and an archive history line is written daily for a problem that never closed. The digest can read it as new once per day.
- Suggested fix: keep obligation keys out of the TTL archive (the sweep owns their lifetime), or have the sweep carry the original `since`.

#### L5. A ring for an item row names no item and no Story

- Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:234-252`
- Quoted:
  ```python
      def _ring_summary(self, row: Obligation) -> str:
          return summary(f"Overdue: {self._settles(row)}; decide the next step")
  ```
  ```python
          }.get(state, "an outcome")
  ```
- Corner case: an item row (`item:<id>`) has no `story_id` and its key segment is not a run state, so the ring says "Overdue: an outcome; decide the next step".
- Consequence: the recipient — especially a shared Agent handling two Stories — cannot tell which item the ring is about, and the ring is noise beside the original item.
- Suggested fix: for an item row, name the item's `summary`/`ref` (read from the opening item) in the ring text, or skip item rows that the sweep itself created (H1).

#### L6. Two tests do not test their names

- Location: `runtime/celestia/shared/domain/entities/test_config.py:323`, `runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py:370`
- Quoted:
  ```python
  def test_should_load_the_obligation_waits_when_timeouts_omits_them():
  ```
  ```python
  def test_should_write_nothing_twice_when_the_loop_replays():
  ```
- Corner case: the config test builds `TimeoutSettings()` and reads its defaults; it never loads a config that omits the keys. The replay test runs the second loop at the same wall time, so the ring notice it writes is not overdue.
- Consequence: a broken config loader or the H1 cascade passes both tests.
- Suggested fix: load a `factory.toml` with an empty `[timeouts]` in the config test, and advance the clock past `item_outcome_wait_min` between the two sweep loops.

## Corners checked with no finding

| Corner | Why it is handled |
| --- | --- |
| a result at an older head | `_building_rows` compares `run.build-result.head` with the newest push `sha`; an older result does not close the row. |
| multiple pushes between results | `newest_by_story` keeps the last push per Story; a newer push supersedes. (Newest is by file order — folded into M5/L5's time-order note.) |
| a settling record that arrives in the same loop as the ring | `open_obligations` drops the settled row before `overdue_actions`; the late outcome writes no further action. (H1 still leaves the ring notice row behind.) |
| a ring item the owner acks but never answers | `_item_settled` keeps a non-notice row open after ack when no outcome follows — the R10 case. |
| `turn.ended unsettled` older than the row | `at > row.opened_at` guards it. |
| a claimed row after a runner restart | `DispatchRefusals` restarts at 0; the documented delay only. |
| `rering_cap=1` | one ring, then health, then Escalation. |
| `escalate_after_min=0` | the runtime schema sets `minimum: 1`, so the loader refuses 0; if a loader bypasses the schema, M2 applies. |
| a `notice`/`health` item | settles on ack (H1 is the consequence of that rule, not this corner). |
| an inbox item whose `to` is a shared Agent | owner and ring use `to`; the shared `agents/<id>/inbox.jsonl` is read and written. |
| two Stories in one Lab | a shared Agent's unsettled turn marks both Stories' rows overdue — RD-15 says "every obligation the session owns". |
| an Escalation that opens and closes between loops | `escalation.is_open` reflects the close, so the parked row opens again. |
| midnight / UTC boundary | every record time is aware UTC `Z`; `deadline_text` keeps `Z`; no naive arithmetic on the normal path. |
| a clock awake but wall time moved backwards | `AwakeDuration.between` clamps at 0, so the sweep delays, never fires early. |
