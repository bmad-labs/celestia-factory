# Blind review: Story 9.23 — round 3 (final)

Commit read: `254bc6a6` (fix `b85442b2`, docs `254bc6a6`). Range `a831ee26...254bc6a6`; Story base `16bde80f`.
Lens: are the round-3 fixes right? An old finding is repeated only where its fix is wrong.
No product edit, no UAT, no VM, no planning edit.

Read in an own copy at `$TMPDIR/celestia-review-blind-9-23-r3/` (tree from `254bc6a6`).
Context read: `epics.md:2758-2780`, `spec-9-23-…md` (`## Round 3`), `report-9-23.md` (`## Round 3`),
`triage-9-23-r1.md`, `review-9-23-blind-r2.md`, `review-9-23-edge-r2.md`,
`designs/09-story-pipeline/obligations.md:85-99`, `designs/01-project-structure/configuration.md:113`.

Gates in the copy: `ruff format --check` 4 files already formatted; `ruff check` All checks passed;
`pytest` over the four touched test modules → **188 passed**.

Verdict: **FAIL**. 3 findings: 1 high, 1 medium, 1 low.

## Findings

| # | Severity | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `restart_on_signal_usecase.py:276`, `:202-204`, `test_restart_on_signal_usecase.py:783-807` | The F2 fix resets `session_restart_cap` on any tick where the session is not stuck, and a relaunched session is always `STARTING` or `IDLE` at the first tick: `self._stuck_restarts.pop(agent, None)` (`:276`) runs from `if entry.status is not SessionStatus.IDLE: self._recover(entry)` (`:202-203`). So every stuck restart resets its own count, the cap can never bind, `session-restart-limit` is never written, and the owner question of AC 4 never opens. `obligations.md:85` says "at most `session_restart_cap` times per session per Factory start"; the comment at `:93` says "its restarts per Factory start". Probe: cap 1, blocked → one restart, relaunch `STARTING` (and `IDLE`) → one `_recover` → `_stuck_restarts` `{}` → the second block restarts again. | Keep the count per session per Factory start: do not pop `_stuck_restarts` in `_recover`. If Q3 must keep a healthy reset, reset only on a busy tick or an acked inbox, never on `STARTING`/`IDLE`. Test: cap 1, restart, relaunch `STARTING`, block again → no second step and one `session-restart-limit:po`. |
| 2 | medium | `wake_agent_handler.py:154`, `:195-196`, `restart_on_signal_usecase.py:278` | The F1 guard re-arm covers a **new** item set only. `_reported` is one flag per Agent and is discarded only at `:154` (inside `started[0] != item_ids`) and in `_forget`. The restart use case clears the same health key for the **same** items on a busy `_recover` (`:203` → `:278`) and on a proven ack; the handler is not told, and `if entry.agent_id in self._reported: return` (`:195`) then writes no problem for the rest of that unproven wake. Probe: key written, key removed as `_recover` does, same unacked item, another `deaf_wake_min` → `health.added == ["deaf-session:po"]`, no second write. AC 2 ("a wake that stays unproven while its session is `idle` for `deaf_wake_min` → one `deaf-session` problem") fails, and so does the AC 3 restart that depends on the key. Note the restart tick runs every 5 s and the wake ring one loop, so `_recover` usually clears the key before the handler can see `BUSY`. | Re-arm the guard from the health file: when `_reported` holds, read `problems()` once and drop the guard if its key is gone, then write again with the same `first_sent_at`. Test: remove the key between two idle ticks with one unacked item → two writes. |
| 3 | low | `sweep_obligations_usecase.py:232`, `:155` | `closed[owner] = max(closed.get(owner, escalation.opened_at), escalation.opened_at)` compares `opened_at` values that may be `None`. `Escalation.of` stores `opened_at=_moment(opened.time)` and does not raise on a bad time, so `escalations_from`'s "one damaged record must not stop the caller" (`escalation.py:104-106`) does not cover it. `_closed_at` is called at `:155` outside every `try`, so one `escalation.opened` line with a whole JSON body and a bad `time` raises `TypeError: '>' not supported between instances of 'NoneType' and 'NoneType'` on every loop, for the rest of the Factory run: no ring, no Escalation, no health. Probe: the seeded line raises out of `execute`. | Skip an escalation whose `opened_at` is `None` in `_closed_at`, as `_maintain_health` does with `_moment`; or make `escalations_from` skip it. Test: a bad-time `escalation.opened` with a close → the sweep still acts. |

## Probes asked for

| Probe | Result |
| --- | --- |
| Ask → close → same rows still overdue (new key) | PASS. Second pass commands one `OpenEscalationCommand` with `…:item:01a25b9:202612060211:20261206T025100:escalation`; one new ask, one pass. |
| Close → new rows | PASS. A fourth overdue row joins the reopened question: "ASMODAY has 4 overdue row(s) …". |
| No third ask while the re-ask is open | PASS. Three later passes command nothing. |
| A closed question with no open row | PASS. No row, no ask. |
| Two owners | PASS. A close on both owners → two asks in one pass, one per owner. |
| Unknown `claude agents` status | PASS. `if status is not None:` (`:132`) keeps the key, the clock and `_reported`; a known `BLOCKED`/`WAITING` still clears. |
| A new item set after a cleared key | PASS for a changed set (`:154`); FAIL for the same set (finding 2). |
| The cap reset on recovery | FAIL (finding 1). `_recover` also runs for `STARTING`/`IDLE`, not only for a proven-healthy session. |
| A marker for an ended agent | PASS. The marker of an agent the registry no longer holds is removed; a live entry's marker survives that loop. |
| A marker question reopens after its close | PASS. A new id and a new ask while the marker stands. |
| The episode suffix | Note only: it is the newest closed question's `opened_at` (`:232`), not its close time, as `report-9-23.md` says. The id still changes per episode, so it works. |

## Carried, not re-scored

`blind-r2` row 4 is unchanged and unclaimed: `_cause` (`:429-437`) still reads every `state.sessions`
entry with no live filter, so a registry entry whose process ended still names `blocked-session` and
offers "Keep waiting for the runner's restart". Round 3 did not touch it.

## Evidence

- `test_probe_r3_sweep.py` — 8 probes: 7 pass, 1 fails (finding 3). `test_probe_r3_wake.py` — 1 probe,
  fails (finding 2). `test_probe_r3_restart.py` — 3 probes: 2 fail (finding 1; the `STARTING` variant
  also fails), 1 passes (ended marker).
- Finding 1: `AFTER FIRST RESTART {'po': 1}` → `AFTER IDLE TICK {}` → the second block writes a
  `signal-restart` step again; `HEALTH []`.
- Finding 2: `assert health.added == ["deaf-session:po", "deaf-session:po"]` gets one; `_reported == {"po"}`
  after the external clear.
- Finding 3: `TypeError` at `sweep_obligations_usecase.py:232` raised through `execute`.
- Probes live only in the copy; the repo is untouched.

## AC trace

| AC | Trace | Result |
| --- | --- | --- |
| 1 | unchanged this round | PASS |
| 2 | unknown status fixed; the same item set after an external clear writes nothing (finding 2) | FAIL |
| 3 | the cap is reset by the relaunch itself, so no limit holds (finding 1) | FAIL |
| 4 | rows named, one ask per owner, a closed question reopens; the marker question never opens at the cap because the cap never binds (finding 1) | FAIL |

Command used for every run:

```bash
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q <files>
```
