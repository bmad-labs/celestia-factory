# `agent.records.search`

| Item | Value |
| --- | --- |
| Method | `agent.records.search` |
| Command | `celestia records search` (JSON on stdin; `celestia records search --help` prints this contract) |
| Description | Search one record file for text, newest first. |
| Group | read |
| Called by | every Role |
| Handled by | `reading` · `ReadingController` → `SearchRecordsUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.records.search` |
| Schema | [`agent.records.search.schema.json`](agent.records.search.schema.json) |
| Requirements | AD-5 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record` | string | Yes | Values: `diary`, `memory`, `handover`, `sessions`, `inbox`, `channel`, `help`, `escalations`, `decisions`, `run-state`, `holdouts`, `staging-holdouts`, `cost`, `grades`, `readiness`, `requests`, `labs`, `wiki-proposals`, `health`, `alerts`, `sleeps` |
| `agent_id` | string (agentId) | No | diary, memory, handover, sessions, inbox |
| `channel` | string (channelName) | No | channel |
| `story_id` | string (storyId) | No | run-state, holdouts, cost, grades |
| `query` | string | Yes |  |
| `limit` | integer | No |  |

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

## Examples

### Search help

**Command**

```sh
celestia records search <<'JSON'
{"record": "help", "query": "seed user", "limit": 5}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.records.search", "params": {"record": "help", "query": "seed user", "limit": 5}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "No match",
  "data": {
    "records": []
  }
}
```
