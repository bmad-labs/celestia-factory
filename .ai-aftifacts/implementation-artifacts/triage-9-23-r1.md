# Story 9.23 round 1: leader triage

Base: `f7381f68`. Reports: `report-9-23-verify.md` (pending), `review-9-23-blind-r1.md`,
`review-9-23-edge-r1.md`, `review-9-23-gap-r1.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| N1 | blind H1, edge H | `deaf-session:<agent>` is cleared only by `_forget` (`wake_agent_handler.py:213`). After an ack (`rewake_inboxes_usecase.py:42` rings nobody) the key stays, so a healthy Agent is restarted up to the cap and then a false Escalation opens. | Clear the key on a proven wake, on the Agent's ack, on a session end, and whenever the session leaves the deaf condition; `_recover` also clears it. Tests: ack → no restart; end → no restart; a proven wake → cleared. |
| N2 | blind M2 | The deaf clock starts only when a rung *lands* (`:181`); when every rung fails there is no problem and the warning repeats every tick. | Start the clock at the first failed wake attempt; write one problem after `deaf_wake_min`; log the warning once per wake. Test: all rungs fail → one problem, one log. |
| N3 | blind M3 | `_ask_limits` runs outside the per-row `try` (`sweep:160`); one refused GitHub write aborts the sweep and skips `_maintain_health`. | Guard it per owner; log and continue. Test with a refusing write. |
| N4 | blind M4, edge M3 | The owner question names only the rows due to escalate (`sweep:253`), not every overdue row of that owner. | Name every overdue row of the owner. Test with two rows, one not yet due for escalation. |
| N5 | blind M5 | A stale `session-restart-limit` marker survives a Factory stop/start → a false "limit reached" question. | Clear or re-key the marker on Factory start. Test. |
| N6 | blind M6 | At the cap, the cap returns before `restart_reason` (`restart:198-202`), so a capped idle deaf session never takes a deploy restart. | Compute the reason before the cap check; a deploy restart stays allowed. Test. |
| N7 | blind M7 | No liveness check (`restart_limits.py:18-21`): a session that ended itself is restarted as blocked and spends the cap. | Check liveness before the restart. Test. |
| N8 | blind M8, edge E5 | `_cause` prefers deaf while `stuck_cause` prefers blocked for a non-idle session; the question can name the wrong cause. | One cause function; the question names the cause the restart used. Test both shapes. |
| N9 | edge E2/E1 | The key is not cleared on a non-idle status or a session end. | Covered by N1. |
| N10 | edge E4 | At the cap the question offers "Keep waiting for the runner's restart", which will not come. | Replace with an action the User can take, or say the limit is reached and the restart will not repeat. Test the text. |
| N11 | gap H1–H3, M1–M6 | The changed-item clock, the `blocked-session` cause, the limit marker plus rows, the cap dedupe, the marker text, the empty-inbox clear, the BUSY marker, the last proven wake, the `_reported` clear — unpinned. | Add the tests named in `review-9-23-gap-r1.md`. |
| N12 | blind low L10 | The new-episode test seeds a row key, so it cannot fail. | Seed no key; assert the episode key. |

## After the fixes

Four gates, verifier re-runs gates and mutants, three fresh reviewers read `f7381f68...<new head>`.
