# `hook.session-start`

| Item | Value |
| --- | --- |
| Method | `hook.session-start` |
| Description | A session started, resumed or compacted. The runner checks the marker and pid, and saves the messaging socket. |
| Group | hook |
| Called by | `hook` |
| Handled by | `sessions` · `SessionsController` → `RegisterSessionStartUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `hook.session-start` |
| Schema | [`hook.session-start.schema.json`](hook.session-start.schema.json) |
| Requirements | AD-1, AD-12 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `session_id` | string (sessionId) | Yes | Claude Code session id from the hook input |
| `pid` | integer | Yes |  |
| `source` | string | Yes | Values: `startup`, `resume`, `clear`, `compact` |
| `marker` | string | Yes | FACTORY_SETTINGS_MARKER from the env |
| `messaging_socket` | string | No |  |
| `cwd` | string | Yes |  |
| `messaging_token` | string | No | The token the session's inbox socket asks for before a message (2.1.308 drops a line without it) |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `decision` | string | Yes | Values: `allow`, `deny` |
| `reason` | string | No |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| refused | CF207 | `SESSION_NOT_FACTORY` | Marker or pid does not match the registry |

## Examples

### Allowed

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.session-start", "params": {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "pid": 48211, "source": "startup", "marker": "n-7f3a", "messaging_socket": "/private/tmp/claude-501/msg-48211.sock", "cwd": "/Users/tannt/.celestia/tannt-shop/work/lab-1/story-1-2", "messaging_token": "tok-48211"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "decision": "allow"
  }
}
```
