# `agent.memory.list`

| Item | Value |
| --- | --- |
| Method | `agent.memory.list` |
| Command | `celestia memory list` (JSON on stdin; `celestia memory list --help` prints this contract) |
| Description | List your active Agent Memory: the notes you added that no later note retired. |
| Group | memory |
| Called by | every Role |
| Handled by | `memory` · `MemoryController` → `ListMemoryUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.memory.list` |
| Schema | [`agent.memory.list.schema.json`](agent.memory.list.schema.json) |
| Requirements | FR-36 |

## Request

No fields.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `entries` |  | array of object | Yes |  |
|  | `id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
|  | `topic` | string | Yes |  |
|  | `text` | string (text) | Yes |  |
|  | `time` | string (date) | Yes | ISO-8601 UTC |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused |

## Examples

### One active note

**Command**

```sh
celestia memory list <<'JSON'
{}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.memory.list", "params": {}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "entries": [
      {
        "id": "0199a6f0-0500-7000-8000-000000000500",
        "topic": "error messages",
        "text": "Labs often return raw exception text to the UI; check every new error path.",
        "time": "2026-11-02T09:00:00Z"
      }
    ]
  }
}
```
