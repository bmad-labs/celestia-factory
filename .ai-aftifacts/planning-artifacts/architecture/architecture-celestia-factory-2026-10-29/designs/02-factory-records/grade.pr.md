# `grade.pr` — PR Graded

| Item | Value |
| --- | --- |
| Kind | `grade.pr` |
| File | `.factory/runs/<story-id>/grades.jsonl` |
| Class | log |
| Writer | runner |
| Module | `delivery` |
| Schema | [`P_GRADE_PR`](P_GRADE_PR.schema.json); record schema [`grade.pr.schema.json`](grade.pr.schema.json) |
| Written when | A PR SHA got its PR Grade (FR-33). |
| Read by | The DM; the runner's merge check; SM-4. |
| Requirements | FR-33, AD-16 |

## Fields

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| **Envelope** |  |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` |  | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` |  | string (date) | Yes | When the writer appended it |
| `agent` |  | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` |  | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` |  | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_GRADE_PR** |  |  |  | PR Grade at one SHA (FR-33) |
| `story_id` |  | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `pr` |  | integer (prNumber) | Yes | GitHub pull request number |
| `sha` |  | string (sha) | Yes | Full git commit SHA |
| `base_sha` |  | string (sha) | Yes | The `staging` commit the diff was graded against (the merge base) |
| `grade` |  | string | Yes | PR Grade or Readiness Grade. Values: `gold`, `silver`, `bronze` |
| `failed_checks` |  | array of string | Yes | Bronze: the checks that failed |
| `risk_flags` |  | array of object | Yes | Silver: the raised flags |
|  | `flag` | string | Yes | Values: `always-review`, `unplanned-dependency`, `major-upgrade`, `breaking-schema`, `breaking-api`, `weakened-test`, `loosened-quality` |
|  | `path` | string | Yes |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Silver

```json
{
  "id": "0199a6f0-0023-7000-8000-000000000023",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "grade.pr",
  "request_id": "runner:grade:43:8c1d2e3f4a5b",
  "story_id": "2-1",
  "pr": 43,
  "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
  "base_sha": "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567",
  "grade": "silver",
  "failed_checks": [],
  "risk_flags": [
    {
      "flag": "always-review",
      "path": "src/payments/refund.py"
    }
  ]
}
```
