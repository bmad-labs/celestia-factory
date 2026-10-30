# `diary.journal` — Diary Journal

| Item | Value |
| --- | --- |
| Kind | `diary.journal` |
| File | `.factory/<agent-dir>/diary/entries.jsonl` |
| Class | log |
| Writer | owner Agent (`celestia diary add`) |
| Module | `memory` |
| Schema | [`P_DIARY`](P_DIARY.schema.json); record schema [`diary.journal.schema.json`](diary.journal.schema.json) |
| Written when | The Agent recorded a step of its work. |
| Read by | The owner at boot (recent entries); the Operations Director in its daily review. |
| Requirements | FR-21, NFR-6 |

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
| `reason` | string | No | Why the decision was made; required for diary.decision |
| `story_id` | string (storyId) | No | Story the entry is about, when there is one |
| `refs` | array (refs) | No | Paths or links, only when the entry is about a file; file content is never pasted |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Dev Agent notes its plan

```json
{
  "id": "0199a6f0-0001-7000-8000-000000000001",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-dev",
  "kind": "diary.journal",
  "request_id": "lab-1-dev:diary:0001",
  "text": "Story 1-2: understood the login form must lock after 5 failed tries; plan: add a counter in the auth service, then the UI message.",
  "story_id": "1-2"
}
```
