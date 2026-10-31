# `inbox.acked` — Inbox Acked

| Item | Value |
| --- | --- |
| Kind | `inbox.acked` |
| File | `.factory/<agent-dir>/inbox.jsonl` |
| Class | log |
| Writer | owner Agent (`celestia inbox`) |
| Module | `talk` |
| Schema | [`P_INBOX_ACKED`](P_INBOX_ACKED.schema.json); record schema [`inbox.acked.schema.json`](inbox.acked.schema.json) |
| Written when | The owner took its waiting items. |
| Read by | The runner's re-wake check. |
| Requirements | D10 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_INBOX_ACKED** |  |  | The owner took these items with celestia inbox |
| `items` | array of string (uuid7) | Yes | Record ids of the inbox.item records |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Dev Agent takes its item

```json
{
  "id": "0199a6f0-000c-7000-8000-00000000000c",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-dev",
  "kind": "inbox.acked",
  "request_id": "lab-1-dev:inbox-ack:0001:1",
  "items": [
    "0199a6f0-0700-7000-8000-000000000700"
  ]
}
```
