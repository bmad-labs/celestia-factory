# `agent.session-log`

| Item | Value |
| --- | --- |
| Method | `agent.session-log` |
| Command | `celestia session-log` (JSON on stdin; `celestia session-log --help` prints this contract) |
| Description | Operations Director only: cut an Agent's Claude Code transcript to one Story (or one session) into slice files you then read in chunks. |
| Group | read |
| Called by | `operations-director` |
| Handled by | `reading` · `ReadingController` → `ReadSessionLogUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.session-log` |
| Schema | [`agent.session-log.schema.json`](agent.session-log.schema.json) |
| Requirements | FR-23, AD-5 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
| `session_id` | string (sessionId) | No | Claude Code session id |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `slices` |  | array of object | Yes |  |
|  | `session_id` | string (sessionId) | Yes | Claude Code session id |
|  | `path` | string | Yes | Slice file in your worktree's .slices/ |
|  | `entries` | integer | Yes |  |
|  | `compacted` | boolean | Yes | The slice crosses a compaction; the summary is kept |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Not the Operations Director |
| invalid | CF102 | `RECORD_UNKNOWN` | No transcript kept (older than 30 days) |
| failed | CF611 | `COMMAND_NOT_BUILT` | This command is not built yet |

## Examples

### Story slice

**Command**

```sh
celestia session-log <<'JSON'
{"agent_id": "lab-1-dev", "story_id": "1-2"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.session-log", "params": {"agent_id": "lab-1-dev", "story_id": "1-2"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "slices": [
      {
        "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        "path": "/Users/tannt/.celestia/tannt-shop/work/operations-director/.slices/lab-1-dev-1-2-0.jsonl",
        "entries": 412,
        "compacted": false
      }
    ]
  }
}
```
