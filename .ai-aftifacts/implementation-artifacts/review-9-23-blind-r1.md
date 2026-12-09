# Blind review: Story 9.23 — round 1

Commit read: `f7381f68` (build `c74a1d1b`, docs `f7381f68`). Range `16bde80f..f7381f68`.
Lens: find 10 things to fix. No product edit, no UAT, no VM, no planning edit.
Tests run in a copy at `$TMPDIR/celestia-review-blind-9-23` (tree extracted from `f7381f68`):
`pytest` over the 12 changed test modules → 502 passed. `ruff check` over the changed modules → pass.
Two probes confirmed findings 1, 2 and 4 (see "Evidence").

## Findings

| # | Severity | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `modules/sessions/commands/handlers/wake_agent_handler.py:213`, `modules/clocks/usecases/rewake_inboxes_usecase.py:42` | `deaf-session:<agent>` is removed only by `_forget`, which runs only inside `WakeAgentCommand`. `RewakeInboxesUseCase` rings an idle Agent only while an **unacked** item is stale, so the normal cure (the Agent acks) issues no wake: `if entry.status is not SessionStatus.IDLE or not self._stale(entry.agent_id, cutoff): continue`. The key stays. `stuck_cause` then answers `deaf-session` for a healthy idle Agent and the runner restarts it every `blocked_session_restart_min` until the cap, then opens a false owner question. | Clear `deaf-session:<agent>` wherever the session is healthy (no unacked item, or `BUSY`), for example a tick reconciliation next to `_recover`, and not only from the wake handler. |
| 2 | medium | `modules/sessions/commands/handlers/wake_agent_handler.py:181`, `:165-167` | `return started[1] if started is not None and started[0] == item_ids else now`. The clock starts only at a rung that **landed**. When socket, bell and keys all fail, `_started` is never set, so `first_sent_at` is `now` on every tick: no `deaf-session` is ever written, and `wake_id` is new each tick so `_no_rung_logged` never suppresses the warning. The N2 log storm returns (probe: 5 calls, 5 warnings, 0 problems). | Seed the clock on the first **attempt** for an item set, not on the first landed rung. Key the once-per-wake log by agent and item set, not by a fresh `wake_id`. |
| 3 | medium | `modules/clocks/usecases/sweep_obligations_usecase.py:160`, `:275`, `:297` | `self._ask_limits(state, now, names)` is outside the per-row `try`. `_ask` calls `self._bus.execute(OpenEscalationCommand(...))`, so one refused GitHub write for a marker-only owner raises out of `execute`: `_maintain_health` never runs and every later marker is skipped (probe: `pytest.raises(FactoryError)`). | Wrap each marker's `_ask` in the same `try/except` the row loop uses, so one owner never stops the sweep. |
| 4 | medium | `modules/clocks/usecases/sweep_obligations_usecase.py:253` | `if candidate.owner == row.owner and candidate.key in state.escalating`. `state.escalating` holds only rows with an `ESCALATION` action this pass. A row still inside its `rering` window, or one that becomes overdue after the issue opened, is never named, and the open check (`:293`) stops any later question. `epics.md:2777-2779` and the spec say the question names **every** overdue row of the owner. | Group by `owner` over every overdue row (add an `overdue` key set beside `escalating`) and name them all. |
| 5 | medium | `modules/sessions/usecases/restart_on_signal_usecase.py:192-200` | The cap marker survives a Factory stop/start: `_stuck_restarts` and `_limit_written` are process memory, `session-restart-limit:<agent>` is in `registry/health.json`. A new runner has count 0 but the marker is there, and `_stuck_step` never removes it before the cap (`return record` at `:194`). The sweep then opens a question that says "the restart limit is reached" while the runner is restarting the session again. | Remove `RESTART_LIMIT_KEY` when a stuck restart is created, or store the runner start time in the marker and ignore a marker older than this start. |
| 6 | medium | `modules/sessions/usecases/restart_on_signal_usecase.py:198-202` | `if self._stuck_restarts.get(agent, 0) >= settings.session_restart_cap:` returns before `reason = restart_reason(...)`. A capped **idle** stuck session therefore never takes a deploy (`runtime-update`) restart, though the old `_add_due` gave an idle session that restart. AD-1 says the deploy restarts whatever still runs the old tree. | Call `restart_reason` before the cap check and let `RUNTIME_UPDATE` through; count only the stuck causes against the cap. |
| 7 | medium | `shared/domain/rules/restart_limits.py:18-21`, `modules/sessions/usecases/restart_on_signal_usecase.py:323-324` | `stuck_cause` trusts the registry status and never checks liveness, while the digest's `blocked_sessions` requires `is_live`. `_sessions` says "Every live Agent" but returns `list(self._registry.sessions())`. A session that ended itself keeps its last status (`_end` does not change the entry), so it is restarted as blocked, rings a dead pane, and spends the cap. | Skip an entry whose process is not live, as `blocked_sessions` does, or drop the entry at `session.ended`. |
| 8 | medium | `modules/clocks/usecases/sweep_obligations_usecase.py:361-364` | `_cause` checks `deaf` first, then `blocked`. `stuck_cause` does the opposite for a non-idle session. A blocked session with a stale deaf key (finding 1) makes the question say `deaf-session` while the runner restarts it as `blocked-session`, and the digest shows a `deaf-session` row for a blocked session. | Derive the cause from `stuck_cause` over the owner's live sessions, so one session has one cause. |
| 9 | low | `modules/clocks/usecases/sweep_obligations_usecase.py:348-349`, `:351` | `if marker is not None: return marker.message` puts the raw health text in the issue: `"delivery-manager: the runner restarted it 2 times..."`. The User sees the agent id, not the display name, and the plan's `"restart <k> of <cap>"` is dropped from the cause-without-limit text. | Build the sentence from the marker's count and time with `display`, and keep the display name in every branch. |
| 10 | low | `modules/clocks/usecases/test_sweep_obligations_usecase.py:1514` | `first = _opened(request_key(f"item:{items[0].id}", "escalation"), ...)`. The test seeds a **row-shaped** id, not an owner-key one, so the open check (prefix `runner:obligation:owner:`) never sees it. The test passes even if the episode segment is removed, so Q1's "new question after the close" is unproven. | Seed `request_key(f"owner:delivery-manager:{episode}", "escalation")`, close it, and assert the new `request_id` differs. |

## Coverage of the requested checks

| Check | Result |
| --- | --- |
| Survey env, every Role and both Lab kinds | PASS. One builder (`session_environment.py:30`), the key at `:49`; all seven `runtime/settings/*.json` carry it; tests green. |
| Deaf clock across the rungs and a "start again" | PASS for a landed rung; FAIL when no rung lands (finding 2). |
| A proven wake clears it | PASS in process; FAIL on the ack path (finding 1). |
| Restart cap across a Factory stop/start | FAIL (finding 5); the counter reset itself is intended. |
| A hold | PASS. `control.paused or control.is_held(agent)` skips, and the tests pin it. |
| A blocked session vs a deaf one | FAIL on a stale key (finding 8); the pure rule is right. |
| A session that ends itself | FAIL (finding 7). |
| Owner key, two owners and one | PASS. `state.opened` plus the log check asks once per owner. |
| A later row while the question is open | FAIL for "names every overdue row" (finding 4); no second issue is correct. |
| Reply routing to an owner that is the DM | PASS. `reply_target` returns `delivery-manager`; the watch writes the item there. |
| Recommendation text | FAIL (finding 9). |

## Evidence

- `probe_findings.py` → `ADDED []`, `NO_RUNG_LOGS 5` (finding 2), and `pytest.raises(FactoryError)` for a marker-only open failure (finding 3).
- `probe_deaf_key.py` → `WAKES []`, `DEAF_KEY ['deaf-session:delivery-manager']` after the Agent acked every item (finding 1).
- `f7381f68:runtime/celestia/shared/domain/rules/health_digest.py:328-330` maps the key to the `deaf-session` check; `P_HEALTH.schema.json` holds the enum value. That part is correct.

## Verdict

FAIL. 10 findings: 1 high, 7 medium, 2 low. Finding 1 is the one to fix before merge: the normal recovery path leaves the deaf key behind and turns a healthy Agent into repeated restarts and a false Escalation.
