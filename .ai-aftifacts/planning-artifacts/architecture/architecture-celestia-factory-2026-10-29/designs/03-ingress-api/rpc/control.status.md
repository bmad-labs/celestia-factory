# `control.status`

| Item | Value |
| --- | --- |
| Method | `control.status` |
| Description | Plain-words status: state, Agents, budget, open Escalations. |
| Group | control |
| Called by | `user` |
| Handled by | `control` · `ControlController` → `GetStatusUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `control.status` |
| Schema | [`control.status.schema.json`](control.status.schema.json) |
| Requirements | FR-2 |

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
|  | `state` | string | Yes | The plain state the summary counts; `status` is Claude Code's own word. Values: `working`, `idle`, `blocked`, `held`, `down` |
| `budget_used` |  | number | Yes | Share of today's budget, 0 to 1 |
| `open_escalations` |  | integer | Yes |  |
| `ended` |  | array of object | No | The Agents the current or last stop terminated, read from the stop record; the runner prints one line per entry before the summary's terminal sentence |
|  | `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
|  | `reason` | string | Yes |  |
|  | `at` | string (date) | Yes | ISO-8601 UTC |
| `guard` |  | string | Yes | The budget guard on; the same value budget.json holds. Values: `normal`, `claims-stopped`, `steps-stopped`, `rate-limited` |
| `health_problems` |  | array of string | Yes | The open health problems, one message each |
| `runtime_sha` |  | ['string', 'null'] | Yes | The SHA of the deployed runtime this runner started from; null when it runs from a checkout |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Called from inside an Agent session: only the User controls the Factory |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |

## Examples

### Status

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.status", "params": {}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "state": "running",
    "summary": "Running. 2 working, 1 idle. Budget used today: 39 %. No guard on. No health problem. No question for you.",
    "agents": [
      {
        "agent_id": "lab-1-dev",
        "display_name": "Albedo",
        "status": "busy",
        "hold": false,
        "state": "working"
      }
    ],
    "budget_used": 0.39,
    "open_escalations": 0,
    "guard": "normal",
    "health_problems": [],
    "runtime_sha": null
  }
}
```
