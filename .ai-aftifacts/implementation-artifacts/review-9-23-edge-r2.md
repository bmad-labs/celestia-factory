# Review 9.23, edge-case hunter, round 2

Scope: `f7381f68...a831ee26`, product files only (`git diff f7381f68 a831ee26 -- runtime/`). Lens:
forgotten corner cases in this round. Skill: `bmad-code-review`, `review-prompts/edge-case-hunter.md`.

Read at `a831ee26` in an own copy at `$TMPDIR/celestia-review-edge-9-23-r2/`. No VM, no UAT run, no
planning artifact edited, no product file edited, nothing left running.

The Story's touched tests run green in the copy:
`runtime/celestia/modules/sessions/commands/handlers/test_wake_agent_handler.py`,
`runtime/celestia/modules/sessions/usecases/test_restart_on_signal_usecase.py`,
`runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py` → `133 passed`.
Five probe tests written in the copy prove F1–F5 below, `5 failed`.

Context read: `epics.md:2758-2780`, `spec-9-23-…md`, `plan-9-23.md` (Q1–Q5),
`report-9-23.md` (`## Round 2`), `triage-9-23-r1.md`, `review-9-23-edge-r1.md`,
`obligations.md`, `restart_limits.py`, `live_session.py`, `flock_session_lock_api.py`,
`json_health_problem_repository.py`, `rewake_inboxes_usecase.py`.

Verdict: **FAIL**.

| Severity | Count |
| --- | --- |
| high | 1 |
| medium | 3 |
| low | 1 |

## Findings

### F1 (high) — a cleared deaf key is never written again for the same Agent

`runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:191`:

```python
if entry.agent_id in self._reported:
    return
```

`_reported` holds one Agent id with no item set. Two places re-arm the deaf clock for a new item set
but neither re-arms the guard (`:148-150`, `:158`):

```python
if state is None and (started is None or started[0] != item_ids):
    self._started[entry.agent_id] = (item_ids, now)
```

`RestartOnSignalUseCase._add_due` clears the key for an idle Agent whose inbox is empty
(`runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:177-180`):

```python
if entry.agent_id in deaf_since and not self._waiting_items(entry.agent_id):
    self._clear_deaf(entry.agent_id)
```

`RewakeInboxesUseCase` rings an idle Agent only while it has an unacked item
(`rewake_inboxes_usecase.py:42-45`). So the handler never runs while the inbox is empty and its
`_reported` set is never discarded.

Input, in order:

1. Item A waits, the Agent is `idle`, every rung stays shut (the N2 case). After `deaf_wake_min` the
   handler writes `deaf-session:po` and `_reported = {po}`; `_states` is `None` because no rung landed.
2. The Agent acks A, so the inbox is empty.
3. The next restart tick clears the key on the empty inbox (`:177-180`).
4. Item B lands. The handler runs with `_states is None`; the item set differs, so `_started` is
   re-armed, but `_reported` still holds `po`.
5. `deaf_wake_min` passes for B. `_report_deaf` returns at `:191`, so no key is written. The sweep
   sees no `deaf-session`; the restart never triggers; no owner question opens. The session stays deaf
   for the rest of the Factory run.

Probe `test_probe_a_new_item_set_after_an_external_clear_never_gets_its_own_deaf_problem` asserts two
`health.added` entries and gets one. Test: none.

Fix: discard `_reported` when the clock is re-armed for a different item set (at `:148-150` and
`:158`), or key `_reported` by `item_ids` like `_no_rung_logged`. The key cleared while a wake is
still in flight (`_states` non-`None`) is handled: the next call reaches `_done` → `_forget`
(`:123-125`, `:213-221`).

### F2 (medium) — the restart count is not reset when the session proves healthy

`runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:258-267`:

```python
def _recover(self, entry: Session) -> None:
    agent = entry.agent_id
    self._stuck_since.pop(agent, None)
    self._limit_written.discard(agent)
    self._clear_deaf(agent)
```

`_stuck_restarts` and `_last_restart_at` survive. `plan-9-23.md:6-7` records the leader decision
"**Q3** the restart count resets when the session proves healthy", while `plan-9-23.md:548-552` marks
option (a) "No reset" recommended. The code implements (a), not the recorded decision.

Input: `session_restart_cap: 1`; the session is `blocked`, restarts once, then goes `busy` (one
`_recover`), then `blocked` again for `blocked_session_restart_min`. `_stuck_restarts[po]` is still 1,
so `_stuck_step` (`:230-232`) writes `session-restart-limit:po` and adds no step. The second episode
had no restart and the User is told the limit is reached.

Probe `test_probe_the_cap_is_not_reset_when_a_session_recovers_then_hangs_again` reads no stop record
and one limit marker. Test `test_should_clear_the_stuck_clock_and_its_marker_when_the_session_is_idle_again`
asserts only `_stuck_since` and `_limit_written`, never `_stuck_restarts`.

Fix: settle Q3 with the leader. If reset: `_recover` also pops `_stuck_restarts[agent]` and
`_last_restart_at[agent]`. If no reset: correct `plan-9-23.md:6-7` and add a test that pins the count
across a recovery.

### F3 (medium) — the marker question preempts the row question and names no row

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:272-282`: `_ask_limits` passes
an empty row tuple for a marker whose owner has no row due to escalate this pass:

```python
escalated = {row.owner for row in state.rows if row.key in state.escalating}
...
self._ask(agent, (), self._cause(agent, state), marker, None, now, names, state)
```

`state.escalating` holds only the rows due to escalate, so an overdue row still inside its ring window
leaves the owner out of `escalated`. `_escalate` later returns from `_ask` because the owner question
is open, then writes the row's escalation record anyway (`:260-270`). That record stops
`overdue_actions` from raising the row again.

Input: owner `delivery-manager` has `session-restart-limit:delivery-manager` and one overdue row whose
first-ring window has not closed. Loop 1 opens "ASMODAY has a session the runner cannot keep alive."
with no row key. Loop 2, after the ring window, the row's escalation is recorded and named in no
question.

Probe `test_probe_the_marker_question_preempts_the_row_question_and_never_names_the_row` reads the
marker-only question. Test `test_should_open_one_owner_escalation_when_a_limit_marker_and_rows_share_the_owner`
covers only rows already due to escalate.

Fix: in `_ask_limits`, pass the owner's rows from `state.rows` with `key in state.overdue` (sorted),
so the one question names them (AC 4). This also makes `_write_overdue` truthful for the row.

### F4 (medium) — a limit marker for a session that no longer exists is never cleared

`restart_on_signal_usecase.py:165-169` clears orphan `deaf-session` keys only:

```python
for agent in [name for name in deaf_since if name not in live_ids]:
    self._clear_deaf(agent)
```

Markers are cleared at Factory start (`:276-288`) or by `_recover` for a live entry (`:265`). An Agent
that reaches the cap and then ends mid-run keeps `session-restart-limit:<agent>`. `_add_due` never
touches it (no entry), and the sweep's `_ask_limits` opens the owner question on every later episode.
The health digest reports the `restart-limit` row for an Agent the registry no longer holds until
`HEALTH_PROBLEM_TTL_HOURS` (24).

Input: cap 1, session `blocked` → one restart → next due tick writes the marker; the registry entry
then disappears (session ended). Three later ticks leave the marker in place; the sweep still asks.

Probe `test_probe_a_limit_marker_stays_when_its_session_ends`. Test: none.

Fix: alongside the orphan deaf loop, clear `session-restart-limit:<agent>` for every marker whose
agent is not in `live_ids` and has no step in the record. A question about a session that no longer
runs cannot help.

### F5 (low) — one health read fault disables the restart-marker clear for the whole run

`restart_on_signal_usecase.py:278-285`:

```python
if self._markers_cleared:
    return
self._markers_cleared = True
try:
    problems = self._health.problems()
except (FactoryError, KeyError, OSError, ValueError) as error:
    logger.warning("registry/health.json did not read; the restart markers stay: %s", error)
    return
```

The flag is set before the read. A transient `OSError` (file replaced, permissions flap) on the first
tick means no later tick tries again, so the N5 stale-marker fix does not run for this Factory start.

Input: a `session-restart-limit:po` marker from the previous Factory start, and the first
`problems()` call raises `OSError`. Tick 2 reads cleanly; the marker stays.

Probe `test_probe_a_first_tick_health_fault_keeps_every_restart_marker_for_ever`. Test
`test_should_clear_a_stale_restart_limit_marker_when_the_runner_starts` has no fault.

Fix: set `_markers_cleared = True` only after a successful read.

## Hunt list, one line each

| Corner | Result |
| --- | --- |
| A key cleared while a wake is in flight | handled with `_states` non-`None`: the next call reaches `_done` → `_forget` (`wake_agent_handler.py:123-125`, `:213-221`). The `_states is None` case is F1. Test: none for both subjects together |
| Two items arriving in the same tick | handled: one set compare (`:148-150`, `:163-170`); two new ids equal one new set. Test `test_should_reset_the_wake_when_the_unacked_item_set_changes` adds one item; the same branch takes any number |
| An ack that empties the inbox, then a new item | F1 when no rung ever landed; handled when `_states` is not `None` (`_done` clears both the clock and `_reported`) |
| A session restarted twice inside `deaf_wake_min` | handled: `_stuck_since[agent] = now` after every restart (`:237`) and the step blocks a second one (`:171-172`); only a `blocked_session_restart_min < deaf_wake_min` config puts two inside the clock, which is that config's contract. Test `test_should_write_one_restart_limit_problem_when_the_cap_is_reached` advances 10 min between restarts |
| A dead pid reused | handled: `is_live` reads the flock first, then requires `--session-id <id>` in the pid command (`live_session.py:19-26`); a reused pid fails the command line. Test `test_should_not_restart_a_session_whose_process_is_gone` |
| A registry fault during cleanup | handled for `_sessions()`: `None` stops the tick before any key is dropped (`:162-164`, `:388-394`). F4 and F5 are the faults it does not cover |
| A limit marker for a session id that no longer exists | F4 |
| The cap reset on recovery (Q3) | F2 |
| Two overdue rows with the same deadline | handled: `state.overdue` holds both, `_ask` names both (`:253-260`), and one pass asks once. Test `test_should_name_every_overdue_row_when_one_is_not_due_to_escalate` uses the same deadline for both rows |

## AC trace (edge lens)

| AC | Trace | Result |
| --- | --- | --- |
| 1 | unchanged this round; no corner found | PASS |
| 2 | one problem per cycle; the guard outlives a new cycle after an external clear (F1) | FAIL |
| 3 | restart spacing, hold, cap and liveness hold; the count is not reset on recovery (F2) | FAIL |
| 4 | every overdue row at open time is named; a marker question can preempt and name none (F3); a marker can outlive its session (F4) | FAIL |

## Probe files and command

Files added in the copy only, never the repo:

- `$TMPDIR/celestia-review-edge-9-23-r2/runtime/celestia/modules/sessions/usecases/test_probe_edge_r2.py`
  — three tests (F2, F4, F5).
- `$TMPDIR/celestia-review-edge-9-23-r2/runtime/celestia/modules/sessions/commands/handlers/test_probe_edge_r2_wake.py`
  — one test (F1).
- `$TMPDIR/celestia-review-edge-9-23-r2/runtime/celestia/modules/clocks/usecases/test_probe_edge_r2_sweep.py`
  — one test (F3).

Command used for every run:

```bash
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q <files>
```

Result: five probes `5 failed`; the three touched test files `133 passed`.

## Deletion check

No product code removed in this round's diff, and no newly dead symbol found: `state.blocked` and the
`SessionStatus` import left with it; `overdue_rows` has one caller. Probes live only in the copy.
