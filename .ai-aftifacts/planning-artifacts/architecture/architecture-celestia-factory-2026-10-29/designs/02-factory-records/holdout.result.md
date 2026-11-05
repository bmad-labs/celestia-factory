# `holdout.result` — Holdout Result

| Item | Value |
| --- | --- |
| Kind | `holdout.result` |
| File | `.factory/runs/<story-id>/holdouts.jsonl (target story); grades/staging-holdouts.jsonl (target staging)` |
| Class | log |
| Writer | App Validator (`celestia holdout result`) |
| Module | `story` |
| Schema | [`P_HOLDOUT_RESULT`](P_HOLDOUT_RESULT.schema.json); record schema [`holdout.result.schema.json`](holdout.result.schema.json) |
| Written when | One Holdout Scenario ran on one SHA. |
| Read by | The Review Lead's packet; the runner's grades; SM-2, SM-8. |
| Requirements | FR-8, FR-9, AD-10 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_HOLDOUT_RESULT** |  |  | One Holdout Scenario run on one SHA. Ids and titles only; never content (AD-10) |
| `story_id` | string (storyId) | No | Absent for a staging validation run |
| `target` | string | Yes | Values: `story`, `staging` |
| `scenario_id` | string | No |  |
| `criterion` | string | No | The Story acceptance criterion this record proves; exactly one of `scenario_id` and `criterion` is present |
| `sha` | string (sha) | Yes | Full git commit SHA |
| `result` | string | Yes | Values: `pass`, `fail` |

Conditional rules:

- When `target` is `story`: `story_id` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| The record carries scenario text | Not possible: the schema has no text field | `CF101` |

## Examples

### Story run

```json
{
  "id": "0199a6f0-0020-7000-8000-000000000020",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-validator",
  "kind": "holdout.result",
  "request_id": "lab-1-validator:holdout:1-2:HS-07:3f9a1c2b7d4e",
  "story_id": "1-2",
  "target": "story",
  "scenario_id": "HS-07",
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "result": "pass"
}
```
