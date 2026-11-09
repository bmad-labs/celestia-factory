# `cost.reading` — Cost Reading

| Item | Value |
| --- | --- |
| Kind | `cost.reading` |
| File | `.factory/runs/<story-id>/cost.jsonl` |
| Class | log |
| Writer | runner |
| Module | `metering` |
| Schema | [`P_COST_READING`](P_COST_READING.schema.json); record schema [`cost.reading.schema.json`](cost.reading.schema.json) |
| Written when | A run state changed; the runner read every session working on the Story (AD-13). |
| Read by | The runner's cost summary. |
| Requirements | SM-6, AD-13 |

## Fields

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| **Envelope** |  |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` |  | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` |  | string (date) | Yes | When the writer appended it |
| `agent` |  | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` |  | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` |  | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_COST_READING** |  |  |  | Cost readings at one run-state change (AD-13) |
| `story_id` |  | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `state` |  | string | Yes | Story run state; moves only as the canon table says. Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `readings` |  | array of object | Yes |  |
|  | `session_id` | string (sessionId) | Yes | Claude Code session id |
|  | `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
|  | `cost_usd` | number (usd) | Yes | Cumulative session cost at this moment |
|  | `cache_write_tokens` | integer | No | Prompt-cache tokens written, when the status line reported them (AD-13) |
|  | `recache_tokens_if_cold` | integer | No | Tokens a cold wake would re-read, when the status line reported them (AD-13) |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### At validating

```json
{
  "id": "0199a6f0-0021-7000-8000-000000000021",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "cost.reading",
  "request_id": "runner:cost:1-2:validating:1",
  "story_id": "1-2",
  "state": "validating",
  "readings": [
    {
      "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
      "agent_id": "lab-1-dev",
      "cost_usd": 3.41
    },
    {
      "session_id": "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d",
      "agent_id": "lab-1-validator",
      "cost_usd": 12.08
    }
  ]
}
```
