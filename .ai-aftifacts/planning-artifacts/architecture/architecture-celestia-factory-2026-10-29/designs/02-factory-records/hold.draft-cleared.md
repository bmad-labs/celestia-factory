# `hold.draft-cleared` — Hold Draft Cleared

| Item | Value |
| --- | --- |
| Kind | `hold.draft-cleared` |
| File | `.factory/<agent-dir>/inbox.jsonl` |
| Class | log |
| Writer | runner (`celestia hold <agent> --clear-draft`) |
| Module | `control` |
| Schema | [`P_HOLD_DRAFT_CLEARED`](P_HOLD_DRAFT_CLEARED.schema.json); record schema [`hold.draft-cleared.schema.json`](hold.draft-cleared.schema.json) |
| Written when | The User cleared a stuck draft from an Agent's prompt line (RD-2). |
| Read by | The User, so a destructive line cannot be lost; the Agent, whose prompt line is now empty. |
| Requirements | RD-2 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_HOLD_DRAFT_CLEARED** |  |  | The User cleared a stuck draft from an Agent's prompt line (RD-2) |
| `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
| `session_id` | string (sessionId) | Yes | Claude Code session id |
| `text` | string | Yes | The cleared prompt line, as the User sees it in the record, cut at 4000 characters |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### User clears a stuck draft

```json
{
  "id": "0199a6f0-000d-7000-8000-00000000000d",
  "time": "2026-12-04T09:00:00Z",
  "agent": "runner",
  "kind": "hold.draft-cleared",
  "request_id": "runner:hold:draft-cleared:lab-1-dev:2026-12-04T09:00",
  "agent_id": "lab-1-dev",
  "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
  "text": "delete the old plan branches and push --force"
}
```
