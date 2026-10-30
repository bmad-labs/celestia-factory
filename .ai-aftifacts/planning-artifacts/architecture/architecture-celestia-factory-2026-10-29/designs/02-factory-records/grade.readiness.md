# `grade.readiness` — Readiness Graded

| Item | Value |
| --- | --- |
| Kind | `grade.readiness` |
| File | `.factory/grades/readiness.jsonl` |
| Class | log |
| Writer | runner |
| Module | `delivery` |
| Schema | [`P_GRADE_READINESS`](P_GRADE_READINESS.schema.json); record schema [`grade.readiness.schema.json`](grade.readiness.schema.json) |
| Written when | `staging` was graded after a merge (FR-32). |
| Read by | The DM (a drop adds a fix Story); SM-10. |
| Requirements | FR-32, SM-10 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_GRADE_READINESS** |  |  | Readiness Grade of staging after a merge (FR-32) |
| `sha` | string (sha) | Yes | staging SHA graded |
| `grade` | string | Yes | PR Grade or Readiness Grade. Values: `gold`, `silver`, `bronze` |
| `previous` | string | Yes | PR Grade or Readiness Grade. Values: `gold`, `silver`, `bronze` |
| `merge_pr` | integer (prNumber) | Yes | The merge that triggered the grade |
| `failed_checks` | array of string | Yes |  |
| `fix_story_id` | string (storyId) | No | Set on the grade that comes back up: the fix that restored it |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Drop after a merge

```json
{
  "id": "0199a6f0-0024-7000-8000-000000000024",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "grade.readiness",
  "request_id": "runner:readiness:3f9a1c2b7d4e",
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "grade": "silver",
  "previous": "gold",
  "merge_pr": 42,
  "failed_checks": [
    "holdouts-on-staging"
  ]
}
```
