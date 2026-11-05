# `review.thread` — Review Thread

| Item | Value |
| --- | --- |
| Kind | `review.thread` |
| File | `.factory/runs/<story-id>/threads.jsonl` |
| Class | log |
| Writer | DM (`celestia review thread`) |
| Module | `story` |
| Schema | [`P_REVIEW_THREAD`](P_REVIEW_THREAD.schema.json); record schema [`review.thread.schema.json`](review.thread.schema.json) |
| Written when | The DM and the Review Lead settled one review thread. |
| Read by | The DM; the runner's PR Grade, which needs every thread agreed (FR-9). |
| Requirements | FR-9, AD-21, D13 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_REVIEW_THREAD** |  |  | One review thread's state; `agreed` true when the DM and the Review Lead settled it (D13) |
| `story_id` | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `pr` | integer (prNumber) | Yes | GitHub pull request number |
| `comment_id` | integer | Yes | GitHub review-comment id that opened the thread |
| `sha` | string (sha) | Yes | Full git commit SHA |
| `agreed` | boolean | Yes |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Thread agreed

```json
{
  "id": "0199a6f0-0026-7000-8000-000000000026",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "review.thread",
  "request_id": "delivery-manager:thread:42:1001",
  "story_id": "1-2",
  "pr": 42,
  "comment_id": 1001,
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "agreed": true
}
```
