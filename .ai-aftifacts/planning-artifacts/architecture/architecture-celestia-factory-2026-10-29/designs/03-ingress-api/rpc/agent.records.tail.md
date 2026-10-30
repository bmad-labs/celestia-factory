# `agent.records.tail`

| Item | Value |
| --- | --- |
| Method | `agent.records.tail` |
| Command | `celestia records tail` (JSON on stdin; `celestia records tail --help` prints this contract) |
| Description | Read the last records of one record file. |
| Group | read |
| Called by | every Role |
| Handled by | `reading` · `ReadingController` → `TailRecordsUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.records.tail` |
| Schema | [`agent.records.tail.schema.json`](agent.records.tail.schema.json) |
| Requirements | AD-5 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record` | string | Yes | Values: `diary`, `memory`, `handover`, `sessions`, `inbox`, `channel`, `help`, `escalations`, `decisions`, `run-state`, `holdouts`, `staging-holdouts`, `cost`, `grades`, `readiness`, `requests`, `labs`, `wiki-proposals`, `health`, `alerts`, `sleeps` |
| `agent_id` | string (agentId) | No | diary, memory, handover, sessions, inbox |
| `channel` | string (channelName) | No | channel |
| `story_id` | string (storyId) | No | run-state, holdouts, cost, grades |
| `n` | integer | No |  |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `records` | array of object | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF102 | `RECORD_UNKNOWN` | No such record file |
| refused | CF103 | `HOLDOUT_PATH_REFUSED` | Holdout paths are not served |

## Examples

### Last diary entries

**Command**

```sh
celestia records tail <<'JSON'
{"record": "diary", "agent_id": "lab-1-dev", "n": 1}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.records.tail", "params": {"record": "diary", "agent_id": "lab-1-dev", "n": 1}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "records": [
      {
        "id": "0199a6f0-0001-7000-8000-000000000001",
        "time": "2026-11-02T09:00:00Z",
        "agent": "lab-1-dev",
        "kind": "diary.journal",
        "request_id": "lab-1-dev:diary:0001",
        "text": "Story 1-2: plan...",
        "story_id": "1-2"
      }
    ]
  }
}
```
