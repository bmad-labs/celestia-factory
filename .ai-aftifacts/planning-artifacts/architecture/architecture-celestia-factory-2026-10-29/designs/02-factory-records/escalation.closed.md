# `escalation.closed` — Escalation Closed

| Item | Value |
| --- | --- |
| Kind | `escalation.closed` |
| File | `.factory/escalations.jsonl` |
| Class | log |
| Writer | opener, or the Operations Director for an Escalation the runner opened (`celestia escalation open` with `close`) |
| Module | `help` |
| Schema | [`P_ESCALATION_CLOSED`](P_ESCALATION_CLOSED.schema.json); record schema [`escalation.closed.schema.json`](escalation.closed.schema.json) |
| Written when | The opener acted on the answer and closed the issue. |
| Read by | SM-1; the Operations Director. |
| Requirements | FR-17 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_ESCALATION_CLOSED** |  |  | The opener acted on the answer and closed the issue |
| `escalation_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `outcome` | string (text) | Yes |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Closed after the answer

```json
{
  "id": "0199a6f0-0019-7000-8000-000000000019",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "escalation.closed",
  "request_id": "delivery-manager:escalation-close:57",
  "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
  "outcome": "Story 1-2 re-dispatched with a 15-minute unlock; PRD FR-12 clarified by Blueprint PR 58."
}
```
