# `session.ended` — Session Ended

| Item | Value |
| --- | --- |
| Kind | `session.ended` |
| File | `.factory/<agent-dir>/sessions.jsonl` |
| Class | log |
| Writer | runner |
| Module | `sessions` |
| Schema | [`P_SESSION_ENDED`](P_SESSION_ENDED.schema.json); record schema [`session.ended.schema.json`](session.ended.schema.json) |
| Written when | A Claude Code session ended, with its reason (D11). |
| Read by | The Operations Director; the runner's restart rules. |
| Requirements | FR-23, FR-36, AD-1 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_SESSION_ENDED** |  |  | A Claude Code session ended (AD-1, D11) |
| `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
| `session_id` | string (sessionId) | Yes | Claude Code session id |
| `end_reason` | string | Yes | Why a session ended (AD-1). Values: `epic-restart`, `story-end`, `runtime-update`, `signal-restart`, `window-closed`, `crash`, `lab-destroyed`, `stop` |
| `compactions` | integer | Yes |  |
| `final_save` | boolean | Yes | false when the final save timed out or a crash skipped it |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Story session ends

```json
{
  "id": "0199a6f0-0009-7000-8000-000000000009",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "session.ended",
  "request_id": "runner:session:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5:end:n-3f9a1c2b4d5e6f70",
  "agent_id": "lab-1-dev",
  "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
  "end_reason": "story-end",
  "compactions": 0,
  "final_save": true
}
```
