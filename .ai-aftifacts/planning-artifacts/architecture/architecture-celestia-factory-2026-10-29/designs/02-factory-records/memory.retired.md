# `memory.retired` — Memory Retired

| Item | Value |
| --- | --- |
| Kind | `memory.retired` |
| File | `.factory/<agent-dir>/memory/entries.jsonl` |
| Class | log |
| Writer | owner Agent (`celestia memory retire`) |
| Module | `memory` |
| Schema | [`P_MEMORY_RETIRED`](P_MEMORY_RETIRED.schema.json); record schema [`memory.retired.schema.json`](memory.retired.schema.json) |
| Written when | A memory note no longer holds; it is skipped at boot. |
| Read by | The owner at session start. |
| Requirements | FR-36 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_MEMORY_RETIRED** |  |  | Retires one memory.added note; the note stays in the log |
| `retires` | string (uuid7) | Yes | Record id of the memory.added note |
| `reason` | string (text) | Yes | Why the note no longer holds |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Retire a note

```json
{
  "id": "0199a6f0-0005-7000-8000-000000000005",
  "time": "2026-11-02T09:00:00Z",
  "agent": "review-lead",
  "kind": "memory.retired",
  "request_id": "review-lead:memory:0009",
  "retires": "0199a6f0-0500-7000-8000-000000000500",
  "reason": "The quality contract now has a lint rule for raw exception text."
}
```
