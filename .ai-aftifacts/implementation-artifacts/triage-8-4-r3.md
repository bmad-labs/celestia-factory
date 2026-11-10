# Triage — Story 8.4, round 3 handoff

Head of the round: `ac9e197`. Three review rounds ran. The same cluster is still open, so the leader
stops the original builder session and hands the residue to a fresh one with exact fixes.

Sources: `report-verify-8-4-r3.md`, `review-blind-hunter-8-4-r3.md`, `review-edge-cases-8-4-r3.md`,
`review-verification-gap-8-4-r3.md`.

Product behaviour is close: all four acceptance criteria pass, the guarded writer holds at process level
in four shell shapes, and the UAT cases are clean. Six concrete defects remain.

## Fix these, exactly

| id | Sev | Location | Defect today | Required fix |
| --- | --- | --- | --- | --- |
| X1 | high | `runner_commands.py:294` `due = printed_at + line_seconds - (watch.poll + cost)` | The line prints after the *next* call, so the gap is `5 - poll - cost_this + cost_next`. Cheap polls followed by one that costs the 2 s bound give **5.998 s**, and the only cadence test gives every call 3 s, so it cannot fail | Budget the worst case, not the measured cost: subtract `watch.poll + STOP_POLL_ANSWER_TIMEOUT`. Add a case with cheap calls then one at the full bound, asserting every gap is `<= 5.0` |
| X2 | medium | `runner_commands.py:283` `names: tuple[str, ...] | None = ()` | A runner that never answers inside the bound is reported as "No Agent is saving" for the whole wait, and the limit message loses `Still saving:` — measured with three Agents saving | Start from `None`, and print the stall wording until a count is actually read |
| X3 | medium | `cli_app.py:196` `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)` | Nothing asserts the 2 s bound: reverting to the 30 s default leaves 87 tests green | Extend the existing start-timeout case (`test_cli_app.py:459`) to record `answer_timeout` per method on `main(["stop"])` and assert `control.status` is 2 s |
| X4 | medium | `runner_commands.py`, the "gone" branch | The bootout leaves `stop.json` with `stopping: true`, so the next `celestia start` answers `CF602` forever (`start_factory_usecase.py:114-120`) | Close or clear the stop record on the gone path so a start is not blocked |
| X5 | medium | same branch | One instantaneous refused connect boots the job out, though launchd `KeepAlive` restarts the runner 3 s later and it would answer `stopped` at 6 s | Require two consecutive connection failures before declaring the runner gone |
| X6 | medium | the unreachable path | The answer carries the `bootctl` "No such process" text instead of its own message | Keep the transport's detail out of the User's message |
| X7 | low | `_replace_stream` inside the guard | A failure while rebinding escapes the guard | Wrap it |
| X8 | low | the AC 4 mapped case, and the spec's `## Verification` | The case never reaches its Given; the spec still describes the pre-fix harness | Fix both |

## Do not

- Reopen S1's writer design, S3's connection-only rule, or the UAT cases' shape. They are verified.
- Touch `control.status`, `_api.json`, any schema, `epics.md`, or any design document.
- Widen the Story.

## Gates and proof

All four gates, counts pasted. For X1 and X3, prove the new assertion fails when the fix is reverted.
Commit on `story/8.4-stop-progress`: `fix(control): hold the stop cadence to five seconds on every path`.
