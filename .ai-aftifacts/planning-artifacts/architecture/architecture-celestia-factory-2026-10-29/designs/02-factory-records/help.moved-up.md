# `help.moved-up` — Help Moved Up

| Item | Value |
| --- | --- |
| Kind | `help.moved-up` |
| File | `.factory/help/requests.jsonl` |
| Class | log |
| Writer | runner (clock) or requester (`celestia help-request move-up`) |
| Module | `clocks, help` |
| Schema | [`P_HELP_MOVED_UP`](P_HELP_MOVED_UP.schema.json); record schema [`help.moved-up.schema.json`](help.moved-up.schema.json) |
| Written when | A Help Request left its step: no reply in 5 minutes, its wait ran out, or the helper could not help. |
| Read by | The next step's helpers; the Operations Director. |
| Requirements | FR-34, D8 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_HELP_MOVED_UP** |  |  | A Help Request leaves its step; the next step's request links back with parent_id |
| `help_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `reason` | string | Yes | Values: `timeout`, `wait-expired`, `cannot-help` |
| `next_help_id` | string (uuid7) | No | The new request at the next step; absent when the DM escalates to the User |
| `escalation_id` | string (uuid7) | No | The Escalation that replaced the step after higher |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Timeout

```json
{
  "id": "0199a6f0-0015-7000-8000-000000000015",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "help.moved-up",
  "request_id": "runner:help-move:0199a6f0-0100-7000-8000-000000000100",
  "help_id": "0199a6f0-0100-7000-8000-000000000100",
  "reason": "timeout",
  "next_help_id": "0199a6f0-0101-7000-8000-000000000101"
}
```
