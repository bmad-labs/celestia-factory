# `memory.added` — Memory Added

| Item | Value |
| --- | --- |
| Kind | `memory.added` |
| File | `.factory/<agent-dir>/memory/entries.jsonl` |
| Class | log |
| Writer | owner Agent (`celestia memory add`) |
| Module | `memory` |
| Schema | [`P_MEMORY_ADDED`](P_MEMORY_ADDED.schema.json); record schema [`memory.added.schema.json`](memory.added.schema.json) |
| Written when | The Agent added a lasting note to its Agent Memory. |
| Read by | The owner, at every session start (Boot read order, AD-1). |
| Requirements | FR-36, PRD §3 Agent Memory |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_MEMORY_ADDED** |  |  | A short, lasting note the Agent loads at every session start (Agent Memory) |
| `topic` | string | Yes | One- to three-word topic |
| `text` | string (text) | Yes | The note |
| `evidence` | array (refs) | No | Decision Record, issue or merged PR that backs a lesson (FR-22) |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Review Lead memory

```json
{
  "id": "0199a6f0-0500-7000-8000-000000000500",
  "time": "2026-11-02T09:00:00Z",
  "agent": "review-lead",
  "kind": "memory.added",
  "request_id": "review-lead:memory:0003",
  "topic": "error messages",
  "text": "Labs often return raw exception text to the UI; check every new error path.",
  "evidence": [
    "https://github.com/tannt/shop/pull/40"
  ]
}
```
