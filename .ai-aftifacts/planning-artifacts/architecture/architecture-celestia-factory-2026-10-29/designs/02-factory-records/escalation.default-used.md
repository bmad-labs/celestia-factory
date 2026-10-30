# `escalation.default-used` — Escalation Default Used

| Item | Value |
| --- | --- |
| Kind | `escalation.default-used` |
| File | `.factory/escalations.jsonl` |
| Class | log |
| Writer | runner |
| Module | `clocks` |
| Schema | [`P_ESCALATION_DEFAULT`](P_ESCALATION_DEFAULT.schema.json); record schema [`escalation.default-used.schema.json`](escalation.default-used.schema.json) |
| Written when | The deadline passed (sleep skipped) and the default was marked safe, so the Factory used it. |
| Read by | The opener (inbox); the User sees the comment on the issue. |
| Requirements | FR-17, AD-12 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_ESCALATION_DEFAULT** |  |  | The deadline passed and the safe default was used |
| `escalation_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `default` | string | Yes |  |
| `awake_hours` | number | Yes | Time open, sleep skipped (AD-12) |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| `default_safe` is false on the Escalation | Never written; the Story waits | `CF302` |

## Examples

### Safe default used

```json
{
  "id": "0199a6f0-0018-7000-8000-000000000018",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "escalation.default-used",
  "request_id": "runner:escalation-default:0199a6f0-0200-7000-8000-000000000200",
  "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
  "default": "Story 1-2 waits; other Stories go on",
  "awake_hours": 24.0
}
```
