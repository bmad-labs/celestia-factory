# `diary.decision` — Diary Decision

| Item | Value |
| --- | --- |
| Kind | `diary.decision` |
| File | `.factory/<agent-dir>/diary/entries.jsonl` |
| Class | log |
| Writer | owner Agent (`celestia diary add`) |
| Module | `memory` |
| Schema | [`P_DIARY`](P_DIARY.schema.json); record schema [`diary.decision.schema.json`](diary.decision.schema.json) |
| Written when | The Agent made a decision and recorded why. |
| Read by | The owner; the Operations Director; FR-35 Handover Notes cite them. |
| Requirements | FR-21, NFR-1, NFR-6 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_DIARY** |  |  | Diary entry of the writing Agent: what it did, a decision with its reason, or a lesson |
| `text` | string (text) | Yes | The entry, in plain words |
| `reason` | string | Yes | Why the decision was made; required for diary.decision |
| `story_id` | string (storyId) | No | Story the entry is about, when there is one |
| `refs` | array (refs) | No | Paths or links, only when the entry is about a file; file content is never pasted |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### DM replans a Story

```json
{
  "id": "0199a6f0-0002-7000-8000-000000000002",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "diary.decision",
  "request_id": "delivery-manager:diary:0042",
  "text": "Re-dispatch Story 1-2 with the lock counter in the session store.",
  "reason": "Review finding 2 cites architecture §4.3: no new table for session data.",
  "story_id": "1-2",
  "refs": [
    "https://github.com/tannt/shop/pull/42#discussion_r1001"
  ]
}
```
