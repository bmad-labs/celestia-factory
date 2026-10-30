# `lab.destroyed` — Lab Destroyed

| Item | Value |
| --- | --- |
| Kind | `lab.destroyed` |
| File | `.factory/labs.jsonl` |
| Class | log |
| Writer | runner, on the DM's `lab-destroy` |
| Module | `delivery` |
| Schema | [`P_LAB_DESTROYED`](P_LAB_DESTROYED.schema.json); record schema [`lab.destroyed.schema.json`](lab.destroyed.schema.json) |
| Written when | A Lab slot closed; it held no active or parked Story. |
| Read by | Every Agent. |
| Requirements | FR-7, AD-20 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_LAB_DESTROYED** |  |  | A Lab slot closes; it held no active or parked Story |
| `lab_id` | string (labId) | Yes | Lab slot id, never reused in a project |
| `work_unit` | string (workUnit) | Yes | Work unit id: epic-<N> or spec-<slug> (the Factory's Epic) |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| The Lab still holds an active or parked Story | Refuse | `CF405` |

## Examples

### Lab 1 after epic-1

```json
{
  "id": "0199a6f0-002b-7000-8000-00000000002b",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "lab.destroyed",
  "request_id": "runner:lab-destroy:lab-1",
  "lab_id": "lab-1",
  "work_unit": "epic-1"
}
```
