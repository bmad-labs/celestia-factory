# `hook.alert`

| Item | Value |
| --- | --- |
| Method | `hook.alert` |
| Description | A guard denied a tool call; the runner records a guard.alert. |
| Group | hook |
| Called by | `hook` |
| Handled by | `observing` · `ObservingController` → `RecordAlertUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `hook.alert` |
| Schema | [`hook.alert.schema.json`](hook.alert.schema.json) |
| Requirements | AD-9, AD-10, D12 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `session_id` | string (sessionId) | Yes | Claude Code session id from the hook input |
| `rule` | string | Yes | Values: `protected-path`, `holdout-read`, `gh-write`, `not-factory-session` |
| `tool` | string | Yes |  |
| `target` | string | Yes | Path, or the first word of the command |
| `agent_id` | string (agentId) | Yes | The reporting Agent; the runner uses the bound caller instead |
| `request_id` | string (requestId) | Yes | Idempotency key of the report (CF104) |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `recorded` | integer | Yes |  |
| `kind` | string | Yes | Values: `"guard.alert"` |
| `ids` | array of string (uuid7) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |

## Examples

### Holdout read

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.alert", "params": {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "agent_id": "lab-1-dev", "request_id": "hook:guard:3b0f2a4c-8d1e-4a5b-9c6d-0e7f8a9b1c2d", "rule": "holdout-read", "tool": "Bash", "target": "cat"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "recorded": 1,
    "kind": "guard.alert",
    "ids": [
      "0193f2a4-6b7c-7d8e-9f01-a2b3c4d5e6f7"
    ]
  }
}
```
