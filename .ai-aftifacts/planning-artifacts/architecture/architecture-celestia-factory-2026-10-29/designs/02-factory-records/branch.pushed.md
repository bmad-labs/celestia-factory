# `branch.pushed` — Branch Pushed

| Item | Value |
| --- | --- |
| Kind | `branch.pushed` |
| File | `.factory/pushes.jsonl` |
| Class | log |
| Writer | the caller's bound id, appended by the runner for its `celestia push` |
| Module | `github_writes` |
| Schema | [`P_BRANCH_PUSHED`](P_BRANCH_PUSHED.schema.json); record schema [`branch.pushed.schema.json`](branch.pushed.schema.json) |
| Written when | An Agent pushed its own branch to GitHub and the runner has the head SHA (AD-8, AD-26). |
| Read by | The obligation sweep (the `building` row). |
| Requirements | AD-8, AD-14, AD-26 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_BRANCH_PUSHED** |  |  | A branch an Agent pushed with `celestia push` (AD-8, AD-26) |
| `branch` | string | Yes |  |
| `sha` | string (sha) | Yes | Full git commit SHA |
| `story_id` | string (storyId) | No | The Story whose worktree pushed; absent for a shared Agent's branch |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### A Dev pushes the Story branch

```json
{
  "id": "0199a6f0-0104-7000-8000-000000000104",
  "time": "2026-12-06T03:27:41Z",
  "agent": "lab-1-dev",
  "kind": "branch.pushed",
  "request_id": "lab-1-dev:push:1-2:2fde47a1",
  "branch": "story/1-2-login-lockout",
  "sha": "2fde47a1e5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0",
  "story_id": "1-2"
}
```
