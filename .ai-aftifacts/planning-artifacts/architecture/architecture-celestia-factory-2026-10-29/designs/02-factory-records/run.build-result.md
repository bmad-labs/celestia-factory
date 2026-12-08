# `run.build-result` — Run Build Result

| Item | Value |
| --- | --- |
| Kind | `run.build-result` |
| File | `.factory/runs/<story-id>/state.jsonl` |
| Class | log |
| Writer | runner |
| Module | `delivery` |
| Schema | [`P_BUILD_RESULT`](P_BUILD_RESULT.schema.json); record schema [`run.build-result.schema.json`](run.build-result.schema.json) |
| Written when | The runner read the result of a Lab run from the spec, `git status` and `HEAD` (AD-6). |
| Read by | The DM (inbox): it validates, re-dispatches or parks. |
| Requirements | FR-30, AD-6 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_BUILD_RESULT** |  |  | What the runner read after a Lab run (AD-6). Never parsed from model text |
| `story_id` | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `status` | string | Yes | Values: `in-review`, `blocked` |
| `spec_path` | string | Yes |  |
| `head` | string (sha) | Yes | Full git commit SHA |
| `baseline_revision` | string (sha) | Yes | Full git commit SHA |
| `dirty` | boolean | Yes | git status shows uncommitted changes |
| `reason` | string | No | blocked reason from the spec, or why the flip is missing |
| `pr` | integer (prNumber) | No | The Story PR number the runner proved, when status is in-review |
| `evidence` | array (refs) | No | Moved run evidence under runs/<story-id>/ |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Built

```json
{
  "id": "0199a6f0-001e-7000-8000-00000000001e",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "run.build-result",
  "request_id": "runner:build:1-2:3f9a1c2b7d4e",
  "story_id": "1-2",
  "status": "in-review",
  "spec_path": ".ai-aftifacts/implementation-artifacts/spec-1-2-login-lockout.md",
  "head": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "baseline_revision": "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567",
  "dirty": false,
  "pr": 42,
  "evidence": [
    "runs/1-2/bmad-build-auto-result-1.md"
  ]
}
```

### Flip missing

```json
{
  "id": "0199a6f0-001f-7000-8000-00000000001f",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "run.build-result",
  "request_id": "runner:build:1-2:8c1d2e3f4a5b",
  "story_id": "1-2",
  "status": "blocked",
  "spec_path": ".ai-aftifacts/implementation-artifacts/spec-1-2-login-lockout.md",
  "head": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
  "baseline_revision": "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567",
  "dirty": true,
  "reason": "status stayed in-progress: no flip to in-review"
}
```
