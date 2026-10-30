# `control.stop`

| Item | Value |
| --- | --- |
| Method | `control.stop` |
| Description | Stop every session in shutdown order, after each final save. |
| Group | control |
| Called by | `user` |
| Handled by | `control` · `ControlController` → `StopFactoryUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `control.stop` |
| Schema | [`control.stop.schema.json`](control.stop.schema.json) |
| Requirements | FR-2, AD-1 |

## Request

No fields.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `state` |  | string | Yes | Values: `running`, `paused`, `stopped` |
| `summary` |  | string | Yes | Plain words for the User |
| `agents` |  | array of object | Yes |  |
|  | `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
|  | `display_name` | string | Yes |  |
|  | `status` | string | Yes | Values: `idle`, `busy`, `waiting`, `blocked`, `down` |
|  | `hold` | boolean | Yes |  |
| `budget_used` |  | number | Yes | Share of today's budget, 0 to 1 |
| `open_escalations` |  | integer | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Called from inside an Agent session: only the User controls the Factory |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |

## Examples

### Stop

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.stop", "params": {}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "state": "stopped",
    "summary": "Done.",
    "agents": [],
    "budget_used": 0.4,
    "open_escalations": 0
  }
}
```
