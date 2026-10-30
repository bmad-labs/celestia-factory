# `escalation.answered` — Escalation Answered

| Item | Value |
| --- | --- |
| Kind | `escalation.answered` |
| File | `.factory/escalations.jsonl` |
| Class | log |
| Writer | the Agent that recorded the User's answer (`celestia decision record`) |
| Module | `help` |
| Schema | [`P_ESCALATION_ANSWERED`](P_ESCALATION_ANSWERED.schema.json); record schema [`escalation.answered.schema.json`](escalation.answered.schema.json) |
| Written when | The User answered; a Decision Record holds the words. |
| Read by | The opener (inbox); the runner stops the deadline clock. |
| Requirements | FR-17, FR-18 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_ESCALATION_ANSWERED** |  |  | The User answered an Escalation |
| `escalation_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `decision_id` | string (uuid7) | Yes | The decision.recorded record |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### User answered

```json
{
  "id": "0199a6f0-0017-7000-8000-000000000017",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "escalation.answered",
  "request_id": "delivery-manager:escalation-answer:57",
  "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
  "decision_id": "0199a6f0-0300-7000-8000-000000000300"
}
```
