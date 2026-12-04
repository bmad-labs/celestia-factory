# `run.state-changed` — Run State Changed

| Item | Value |
| --- | --- |
| Kind | `run.state-changed` |
| File | `.factory/runs/<story-id>/state.jsonl` |
| Class | log |
| Writer | the writer of the target state (canon Status transitions) |
| Module | `story, delivery` |
| Schema | [`P_RUN_STATE`](P_RUN_STATE.schema.json); record schema [`run.state-changed.schema.json`](run.state-changed.schema.json) |
| Written when | A Story moved to a new run state. |
| Read by | The runner (dispatch, cost readings); the DM; the Progress Board status. |
| Requirements | FR-7, FR-11, AD-11 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_RUN_STATE** |  |  | A Story run-state move (canon Status transitions) |
| `story_id` | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `from` | string or null | Yes | Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `to` | string | Yes | Story run state; moves only as the canon table says. Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `lab_id` | string (labId) | No | Required for claimed |
| `pr` | integer (prNumber) | No | GitHub pull request number |
| `sha` | string (sha) | No | The SHA the state is about: on `claimed`, the `origin/staging` commit a `feature` or `fix` Story worktree starts from, or the `origin/main` commit a `kind: setup` Story worktree starts from (AD-23); the validated, reviewed or graded SHA from `validating` on |
| `reason` | string | No | Why, in one line |
| `lab_loop` | integer | No | Lab loops so far, after this move |
| `review_cycle` | integer | No | Review Cycles so far, after this move |

Conditional rules:

- When `to` is `claimed`: `lab_id`, `sha` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| The move is not in the canon table | Refuse | `CF302` |
| The writer does not own the target state | Refuse | `CF303` |

## Examples

### DM claims Story 1-2

```json
{
  "id": "0199a6f0-001c-7000-8000-00000000001c",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "run.state-changed",
  "request_id": "delivery-manager:run:1-2:claimed:1",
  "story_id": "1-2",
  "from": null,
  "to": "claimed",
  "lab_id": "lab-1",
  "reason": "Next ready Story in the global order",
  "lab_loop": 0,
  "review_cycle": 0,
  "sha": "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"
}
```

### Runner merges

```json
{
  "id": "0199a6f0-001d-7000-8000-00000000001d",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "run.state-changed",
  "request_id": "runner:run:1-2:merged",
  "story_id": "1-2",
  "from": "merging",
  "to": "merged",
  "pr": 42,
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "lab_loop": 2,
  "review_cycle": 1
}
```
