# `request.refused` — Request Refused

| Item | Value |
| --- | --- |
| Kind | `request.refused` |
| File | `.factory/requests.jsonl` |
| Class | log |
| Writer | runner |
| Module | `delivery` |
| Schema | [`P_REQUEST_REFUSED`](P_REQUEST_REFUSED.schema.json); record schema [`request.refused.schema.json`](request.refused.schema.json) |
| Written when | The runner refused a request; nothing was done. |
| Read by | The DM (inbox). |
| Requirements | AD-16 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_REQUEST_REFUSED** |  |  | The runner refused a request |
| `request_ref` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `action` | string | Yes | Privileged action the DM, the Operations Director for `merge-proposal`, or the PO for `refresh-refs`, asks the runner for (AD-16, D15). Values: `merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`, `board-status`, `merge-proposal`, `refresh-refs` |
| `code` | string (errorCode) | Yes | Factory code (01-project-structure/error-codes.md) |
| `message` | string | Yes |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Stale base

```json
{
  "id": "0199a6f0-0029-7000-8000-000000000029",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "request.refused",
  "request_id": "runner:request-refused:0199a6f0-0400-7000-8000-000000000400",
  "request_ref": "0199a6f0-0400-7000-8000-000000000400",
  "action": "merge",
  "code": "CF402",
  "message": "staging moved since the grade; rebase, then validate, review and grade again"
}
```
