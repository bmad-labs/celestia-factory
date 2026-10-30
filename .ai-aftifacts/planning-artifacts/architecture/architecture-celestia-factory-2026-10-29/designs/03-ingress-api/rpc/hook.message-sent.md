# `hook.message-sent`

| Item | Value |
| --- | --- |
| Method | `hook.message-sent` |
| Description | A SendMessage was delivered; the runner records it in the dm Channel. |
| Group | hook |
| Called by | `hook` |
| Handled by | `observing` · `ObservingController` → `RecordSentMessageUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `hook.message-sent` |
| Schema | [`hook.message-sent.schema.json`](hook.message-sent.schema.json) |
| Requirements | FR-19, AD-3 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `session_id` | string (sessionId) | Yes | Claude Code session id from the hook input |
| `to` | string | Yes | Recipient as given to SendMessage |
| `text` | string (text) | Yes |  |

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

### Recorded

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.message-sent", "params": {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "to": "Sucrose", "text": "Which seed user do you use?"}}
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
