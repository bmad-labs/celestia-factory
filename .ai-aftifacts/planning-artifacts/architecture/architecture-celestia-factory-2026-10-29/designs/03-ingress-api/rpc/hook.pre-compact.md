# `hook.pre-compact`

| Item | Value |
| --- | --- |
| Method | `hook.pre-compact` |
| Description | A compaction starts; the runner counts it for the restart limits. |
| Group | hook |
| Called by | `hook` |
| Handled by | `observing` · `ObservingController` → `RecordCompactionUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `hook.pre-compact` |
| Schema | [`hook.pre-compact.schema.json`](hook.pre-compact.schema.json) |
| Requirements | AD-1 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `session_id` | string (sessionId) | Yes | Claude Code session id from the hook input |
| `trigger` | string | Yes | Values: `auto`, `manual` |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

`data` is an empty object.

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |

## Examples

### Auto

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.pre-compact", "params": {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "trigger": "auto"}}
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
