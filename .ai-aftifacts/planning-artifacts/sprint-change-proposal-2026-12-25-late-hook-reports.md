# Sprint change proposal: keep the report of a hook that left

Date: 2026-12-25. Status: approved by the User on 2026-12-25. The document edits are applied. Scope: minor.

## 1. Issue

A hook waits 2 s for the runner and then ends. The runner has one worker thread, and a timer entry can hold it for longer. The runner read the process chain of the caller only when the worker was free. The hook had ended by then, so the chain was empty and the runner refused the report with `CF207`.

The `SessionStart` report with source `compact` starts the restore step. When it was lost, the session got no restore message, and `celestia status` said that the compaction did not start.

## 2. Evidence

In the transcripts of one product, 12 of 57 `SessionStart` reports with source `compact` got no answer within 2 s. On 2026-12-25 two sessions compacted, lost this report and stayed in the step `compact-sent`.

## 3. Impact

PRD, epics and spine: none. AD-2 stays: the process chain still names the caller.

| Artifact | Change |
| --- | --- |
| `03-ingress-api/runner-socket.md` | the `Binding` row names the calls whose chain is read at once |
| `05-claude-code-integration/hooks.md` | one new row, `Runner busy` |

New sentence in the `Binding` row, before "A peer that exited before binding":

> For a hook report the runner reads the chain when the call arrives, before the call waits for the worker, so it keeps the report of a hook that left. `hook.turn-check` and every other method read the chain on the worker.

New row in `hooks.md`, after `Runner down`:

> | Runner busy | A hook that got no answer in 2 s goes on by itself. The runner still records its report. A late `hook.turn-check` is refused (`CF207`), because its answer reaches nobody |

## 4. Limits

A late `hook.turn-check` is still lost, and the turn then ends without the check. The sweep of open items finds what the turn left open.

The worker is still busy for more than 2 s at times. This change does not make it faster.

## 5. Handoff

Developer. Done when all tests pass and the design checks report no new problem.
