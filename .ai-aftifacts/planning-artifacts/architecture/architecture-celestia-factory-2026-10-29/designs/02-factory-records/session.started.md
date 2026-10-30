# `session.started` — Session Started

| Item | Value |
| --- | --- |
| Kind | `session.started` |
| File | `.factory/<agent-dir>/sessions.jsonl` |
| Class | log |
| Writer | runner |
| Module | `sessions` |
| Schema | [`P_SESSION_STARTED`](P_SESSION_STARTED.schema.json); record schema [`session.started.schema.json`](session.started.schema.json) |
| Written when | A Claude Code session started or was resumed by the runner (D11). |
| Read by | The Operations Director (session logs, cost); `celestia session-log`. |
| Requirements | FR-3, FR-23, AD-1 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_SESSION_STARTED** |  |  | A Claude Code session started or resumed (AD-1, D11) |
| `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
| `session_id` | string (sessionId) | Yes | Claude Code session id |
| `resumed` | boolean | Yes | true when the runner resumed an existing session id |
| `display_name` | string | Yes | Name from the active Term Set, used by SendMessage |
| `cwd` | string | Yes | Working directory (worktree) of the session |
| `model` | string | Yes | Profile model |
| `effort` | string | Yes | Profile effort. Values: `low`, `medium`, `high`, `xhigh`, `max` |
| `autocompact_window` | integer | Yes |  |
| `runtime_sha` | string (sha) | Yes | Locked deploy the session runs from |
| `transcript` | string | Yes | Transcript path in the Factory config folder |
| `story_id` | string (storyId) | No | Dev Agent sessions only: the one Story of the session |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Dev Agent session for Story 1-2

```json
{
  "id": "0199a6f0-0008-7000-8000-000000000008",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "session.started",
  "request_id": "runner:session:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5:start",
  "agent_id": "lab-1-dev",
  "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
  "resumed": false,
  "display_name": "Albedo",
  "cwd": "/Users/tannt/.celestia/tannt-shop/work/lab-1/story-1-2",
  "model": "claude-sonnet-5-5",
  "effort": "high",
  "autocompact_window": 500000,
  "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
  "transcript": "/Users/tannt/.celestia/tannt-shop/claude/projects/-Users-tannt--celestia-tannt-shop-work-lab-1-story-1-2/6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5.jsonl",
  "story_id": "1-2"
}
```
