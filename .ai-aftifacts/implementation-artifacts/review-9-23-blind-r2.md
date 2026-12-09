# Blind review: Story 9.23 — round 2

Commit read: `a831ee26` (fix `52bf46e0`, docs `a831ee26`). Range `f7381f68...a831ee26`.
Lens: are the N1–N12 fixes right? An old finding is repeated only where its fix is wrong.
No product edit, no UAT, no VM, no planning edit.
Tests ran in a copy at `$TMPDIR/celestia-review-blind-9-23-r2/` (tree extracted from `a831ee26`):
`pytest` over the five changed modules (wake, restart, sweep, restart limits, health digest) → 205
passed. `ruff check` over the eight changed files → pass.
Three probes are in the copy; they are not product code (see "Evidence").

## Findings

| # | Severity | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `obligations.py:130`, `sweep_obligations_usecase.py:295-298`, `open_escalation_usecase.py:59-61`, `test_sweep_obligations_usecase.py:1690` | N12/Q1 is not fixed: a closed owner question never reopens for the same rows. `and not any(record.fields.get("action") == ESCALATION for record in done)` (`obligations.py:130`) stops a second ESCALATION action for a row that already has one, so `_ask` never runs again. Even if it ran, `episode = f"{rows[0].key[:12]}:{rows[0].opened_at:%Y%m%d%H%M}"` is fixed for the row set, so the new id equals the closed one; the real handler finds the earlier record (`open_escalation_usecase.py:59-61`) and returns it, or raises `CF104` when the context moved. The N12 test seeds a *different* old episode (`item:old:202001010000`), so it cannot fail on this path. Probe: the second sweep issued no command. | Make the episode advance per episode, not per row set (for example a per-owner closed count or the first open time that the close changes); and let a row re-escalate after its question closed. Test the real path: run the sweep, close the record, run the sweep with the same rows, assert a new `request_id` and a new ask. |
| 2 | medium | `wake_agent_handler.py:130-133` | The N1 clear treats an unknown status as "not idle". `_status` returns `None` on a failed `claude agents --json` (`:313`) and on a pid the list does not hold. `if status != SessionStatus.IDLE:` then `self._forget(entry.agent_id)` clears the deaf key, drops `_started`, and discards `_reported`. A transient agents fault therefore resets the deaf clock on every tick and AC2 writes no problem; the restart use case also sees no key. Probe: with `FakeAgents` raising, the key is removed and `health.added` stays `[]` after six ticks. | Clear only on a known non-idle status: `if status is not None and status != SessionStatus.IDLE:`. Keep the key and the clock on `None`; the restart tick already drops a key whose entry is dead through `_live` (N7), so the session-end case stays covered. |
| 3 | medium | `sweep_obligations_usecase.py:274-279` | The N4 fix stops at `_escalate`; the limit-marker path still passes no rows: `self._ask(agent, (), self._cause(agent, state), marker, None, now, names, state)`. When a marker owner has overdue rows that were escalated in an earlier pass, `state.escalating` is empty, `_ask_limits` asks with `rows=()`, and the question is `"ASMODAY has a session the runner cannot keep alive."` with no row named. Probe: three overdue rows plus their escalation records plus one marker → the question names none. The N11 test (`test_sweep_obligations_usecase.py:1666`) seeds no escalation records, so it only tests the escalation-due case. | Pass every overdue row of the marker owner: `rows = sorted(candidate for candidate in state.rows if candidate.owner == agent and candidate.key in state.overdue)`, as `_escalate` does. Test with the rows already escalated. |
| 4 | low | `sweep_obligations_usecase.py:379-387` | The N8 cause helper does not hold to the restart's live-session filter, although its docstring says "live session": `for session in state.sessions:` / `cause = stuck_cause(session, state.deaf)`. `_add_due` calls `stuck_cause` only after `_live` (`restart_on_signal_usecase.py:173-176`). A registry entry whose process ended but still holds status `blocked` or `waiting` names `blocked-session` and offers "Keep waiting for the runner's restart", which the restart skips. | Reuse the same filter: skip a session whose process is gone before `stuck_cause`, or have `_cause` accept the restart's answer. Test a dead entry with status `blocked`. |
| 5 | low | `restart_on_signal_usecase.py:278-280` | The N5 clear runs once and cannot retry: `self._markers_cleared = True` is set before `self._health.problems()`. If that first read raises, the method returns with the flag set, so every marker from the previous Factory start survives the whole process. At the next audit the sweep can still ask "the restart limit is reached" while the runner is on restart 0. | Set `_markers_cleared = True` only after a successful read and a successful removal of every marker; on a read fault leave it false so the next tick retries. |
| 6 | low | `wake_agent_handler.py:141-152` | The changed-item-set reset only clears the key when a rung has landed. In the no-rung cycle (the N2 case) `state is None`, so `if state is not None and state.item_ids != item_ids:` is skipped: `_started` is reseeded at `:147-150`, but the `deaf-session` key, its `since`, and `_reported` stay. The restart then measures `blocked_session_restart_min` from the old `since`, and the message keeps the old clock, although the spec says a changed item set starts again. | Pop the key and `_reported` for the agent when `started[0] != item_ids`, before reseeding, so the new item set gets one new problem after `deaf_wake_min`. Test the no-rung cycle with a later item. |

## Probe results

| Probe | Result |
| --- | --- |
| Ack then silence | PASS. Handler `_done`/`_forget` on the ack, restart clears when `_waiting_items` is false; tests pin both. |
| Session end | PASS for no registry entry: the handler's `_forget` and the restart's orphan loop (`:166-169`) clear the key. |
| A dead pid | PASS. `_live` skips the entry (`:173-176`), and `test_should_not_restart_a_session_whose_process_is_gone` pins it. |
| A non-idle status | PASS for a known status; FAIL for an unknown one (finding 2). |
| A proven wake | PASS. `_done` calls `_forget`; the key and the clock are cleared. |
| Cap with a deploy restart | PASS. `restart_reason` runs before the cap (`:226-233`), and the deploy step is not counted; the test covers it. |
| Limit marker across a Factory start | PASS on a clean read (`_clear_restart_limits` removes it); FAIL after a first-tick read fault (finding 5). |
| Registry read fault | PASS. `_sessions` returns `None` and `_add_due` returns early, so no key is cleared. |
| Two owners | PASS. `_ask` is keyed per owner; `state.opened` and the open check hold. |
| An owner that is the DM | PASS. The owner key and `reply_target` route are unchanged; the sweep opens as `RUNNER` and the reply names the owner. |

## Evidence

- `test_probe_q1.py` → the first sweep opens `runner:obligation:owner:delivery-manager:item:…:escalation`; after the closed record and a 600 s advance, the second sweep issues **no new command**. The id is identical in the `SECOND` print.
- `test_probe_q1b.py` → the closed record is found by `find_by_request_id`; `_answer_again` returns it without an issue when the ask is equal, so no new question.
- `test_probe_limit_rows.py` → `Q ASMODAY has a session the runner cannot keep alive. How should the Factory go on?`; no `item:` key appears (finding 3).
- `test_probe_deaf_clock.py` → with `FakeAgents` raising, `deaf-session:po` is removed from `health.open`, and `health.added == []` after six 120 s ticks (finding 2).
- `205 passed` for `test_wake_agent_handler.py`, `test_restart_on_signal_usecase.py`, `test_sweep_obligations_usecase.py`, `test_restart_limits.py`, `test_health_digest.py`; `ruff check` over the changed files → `All checks passed!`.

## Verdict

FAIL. 6 findings: 1 high, 2 medium, 3 low. The N12 fix is the one to reject before merge: the closed-question path still cannot open a second ask for the same rows, and the test that claims to prove it cannot fail. The N1 status-fault clear and the N4 marker question are one-condition fixes.
