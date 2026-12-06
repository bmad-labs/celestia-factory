# `turn.ended` — Turn Ended

| Item | Value |
| --- | --- |
| Kind | `turn.ended` |
| File | `.factory/<agent-dir>/turns.jsonl` |
| Class | log |
| Writer | runner, for the owner's `celestia turn done`, or for the Stop contract when it lets an unsettled turn go |
| Module | `sessions` |
| Schema | [`P_TURN_ENDED`](P_TURN_ENDED.schema.json); record schema [`turn.ended.schema.json`](turn.ended.schema.json) |
| Written when | An Agent turn ended with no other outcome: the Agent said nothing comes next, or the Stop contract blocked it 8 times (AD-26, RD-14, RD-15). |
| Read by | The obligation sweep, which treats `unsettled` as overdue at once; the Operations Director. |
| Requirements | AD-26, FR-27, FR-34 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_TURN_ENDED** |  |  | An Agent turn ended with no Factory outcome to show: the Agent said nothing comes next, or the Stop contract let an unsettled turn go (AD-26) |
| `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
| `session_id` | string (sessionId) | Yes | Claude Code session id |
| `next` | string | Yes | `none`: the Agent judged that nothing comes next (`celestia turn done`); `unsettled`: the Stop contract blocked the turn 8 times and let it go, so the obligation ledger takes over. Values: `none`, `unsettled` |
| `reason` | string | No | The Agent's own words for `none`; the runner's summary of what was missing for `unsettled` |
| `blocks` | integer | No | Stop-contract blocks in this turn, counted by the runner (RD-15) |

Conditional rules:

- When `next` is `none`: `reason` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Agent says nothing comes next

```json
{
  "id": "0199a6f0-0101-7000-8000-000000000101",
  "time": "2026-12-07T09:00:00Z",
  "agent": "review-lead",
  "kind": "turn.ended",
  "request_id": "review-lead:turn:6f1c2d3e:1",
  "agent_id": "review-lead",
  "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
  "next": "none",
  "reason": "The DM's message was a thank-you; no PR waits for my review."
}
```

### Stop contract lets an unsettled turn go

```json
{
  "id": "0199a6f0-0102-7000-8000-000000000102",
  "time": "2026-12-07T09:05:00Z",
  "agent": "runner",
  "kind": "turn.ended",
  "request_id": "runner:turn:unsettled:delivery-manager:7a2b3c4d:3",
  "agent_id": "delivery-manager",
  "session_id": "7a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
  "next": "unsettled",
  "reason": "No outcome after 8 blocks; open: item 0199a6f0-0042 (validation pass for todo-cli.1)",
  "blocks": 8
}
```
