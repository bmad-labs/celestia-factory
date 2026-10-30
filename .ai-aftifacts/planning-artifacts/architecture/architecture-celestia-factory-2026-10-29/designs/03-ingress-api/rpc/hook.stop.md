# `hook.stop`

| Item | Value |
| --- | --- |
| Method | `hook.stop` |
| Description | A Dev Agent turn ended; the runner reads the Lab run result from the worktree. |
| Group | hook |
| Called by | `hook` |
| Handled by | `delivery` · `DeliveryController` → `ReadBuildResultUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `hook.stop` |
| Schema | [`hook.stop.schema.json`](hook.stop.schema.json) |
| Requirements | FR-30, AD-6 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `session_id` | string (sessionId) | Yes | Claude Code session id from the hook input |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

`data` is an empty object.

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| refused | CF207 | `SESSION_NOT_FACTORY` | Unknown session |

## Examples

### Stop

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.stop", "params": {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {}
}
```
