# `request.done` — Request Done

| Item | Value |
| --- | --- |
| Kind | `request.done` |
| File | `.factory/requests.jsonl` |
| Class | log |
| Writer | runner |
| Module | `delivery` |
| Schema | [`P_REQUEST_DONE`](P_REQUEST_DONE.schema.json); record schema [`request.done.schema.json`](request.done.schema.json) |
| Written when | The runner carried out a request. |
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
| **P_REQUEST_DONE** |  |  | The runner finished a request |
| `request_ref` | string (uuid7) | Yes | The request.submitted record |
| `action` | string | Yes | Privileged action the DM, the Operations Director for `merge-proposal`, or the PO for `refresh-refs`, asks the runner for (AD-16, D15). Values: `merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`, `board-status`, `merge-proposal`, `refresh-refs` |
| `outcome` | string | Yes | One line: what happened |
| `outside_key` | string | Yes | Outside-action key used (AD-16) |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Merged

```json
{
  "id": "0199a6f0-0028-7000-8000-000000000028",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "request.done",
  "request_id": "runner:request-done:0199a6f0-0400-7000-8000-000000000400",
  "request_ref": "0199a6f0-0400-7000-8000-000000000400",
  "action": "merge",
  "outcome": "PR 42 squash-merged to staging as 1-2: login lockout",
  "outside_key": "merge:42:3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
}
```
