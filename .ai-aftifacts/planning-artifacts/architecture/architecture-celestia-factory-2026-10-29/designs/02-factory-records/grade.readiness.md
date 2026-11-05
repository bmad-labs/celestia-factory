# `grade.readiness` — Readiness Graded

| Item | Value |
| --- | --- |
| Kind | `grade.readiness` |
| File | `.factory/grades/readiness.jsonl` |
| Class | log |
| Writer | runner |
| Module | `delivery` |
| Schema | [`P_GRADE_READINESS`](P_GRADE_READINESS.schema.json); record schema [`grade.readiness.schema.json`](grade.readiness.schema.json) |
| Written when | `staging` was graded at Factory start or after a merge (FR-32). |
| Read by | The PO (a start grade below Silver plans setup Stories); the DM (a drop adds a fix Story); SM-10. |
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
| **P_GRADE_READINESS** |  |  | Readiness Grade of staging at start or after a merge (FR-32). One record per merge PR: the loop grades each merge whose record is absent, so two merges inside the settle window get two records and a drop names its own merge |
| `sha` | string (sha) | Yes | staging SHA graded |
| `grade` | string | Yes | PR Grade or Readiness Grade. Values: `gold`, `silver`, `bronze` |
| `trigger` | string | Yes | start = graded at Factory start; merge = graded after a merge to staging. Values: `start`, `merge` |
| `previous` | string | No | The grade before the merge; absent at start. Values: `gold`, `silver`, `bronze` |
| `merge_pr` | integer (prNumber) | No | The merge that triggered the grade; absent at start |
| `lowered_by_pr` | integer (prNumber) | No | The merge that lowered the grade since `previous`; set on the first grade that comes back up, and absent when no drop is open |
| `failed_checks` | array of string | Yes |  |
| `fix_story_id` | string (storyId) | No | Set on the grade that comes back up when a Story restored it |
| `fix_pr` | integer (prNumber) | No | Set on the grade that comes back up when a Plan PR or a Wiki publish, not a Story, restored it |

Conditional rules:

- When `trigger` is `merge`: `previous`, `merge_pr` required.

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
  "trigger": "merge",
  "previous": "gold",
  "merge_pr": 42,
  "failed_checks": [
    "holdouts-on-staging"
  ]
}
```

### Grade at start

```json
{
  "id": "0199a6f0-0031-7000-8000-000000000031",
  "time": "2026-11-02T08:55:00Z",
  "agent": "runner",
  "kind": "grade.readiness",
  "request_id": "runner:readiness:0a1b2c3d4e5f",
  "sha": "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567",
  "grade": "bronze",
  "trigger": "start",
  "failed_checks": [
    "ci-workflow",
    "app-start"
  ]
}
```
