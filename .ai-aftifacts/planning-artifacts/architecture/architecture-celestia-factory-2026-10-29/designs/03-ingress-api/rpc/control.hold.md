# `control.hold`

| Item | Value |
| --- | --- |
| Method | `control.hold` |
| Description | Set or clear one Agent's hold flag: no send-keys wake while the User types in its window. With `clear_draft`, clear the Agent's stuck prompt line and record the cleared text; the Agent must be `idle`. Give `hold`, `clear_draft`, or both; with `clear_draft` alone the hold flag does not change. |
| Group | control |
| Called by | `user` |
| Handled by | `control` · `ControlController` → `SetHoldUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `control.hold` |
| Schema | [`control.hold.schema.json`](control.hold.schema.json) |
| Requirements | AD-12 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `agent_id` | string | Yes | A fixed Agent id (`po`, `lab-1-dev`) or the display name the active Term Set gives it |
| `hold` | boolean | No | Set or clear the flag. Omit it, with `clear_draft`, to leave the flag as it is |
| `clear_draft` | boolean | No | Clear the Agent's prompt line with an interrupt and a line kill, and write one `hold.draft-cleared` record (RD-2). Refused when the Agent is not `idle` |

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
| invalid | CF102 | `RECORD_UNKNOWN` | No such Agent |
| refused | CF302 | `STATE_MOVE_INVALID` | `clear_draft` was asked for, and the Agent is not idle |
| refused | CF302 | `STATE_MOVE_INVALID` | Neither `hold` nor `clear_draft` is given |

## Examples

### Hold

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.hold", "params": {"agent_id": "review-lead", "hold": true}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "state": "running",
    "summary": "Neuvillette is on hold.",
    "agents": [],
    "budget_used": 0.4,
    "open_escalations": 0
  }
}
```

### Clear a draft without changing the hold flag

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.hold", "params": {"agent_id": "lab-1-dev", "clear_draft": true}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "state": "running",
    "summary": "Albedo's draft was cleared; the hold flag did not change.",
    "agents": [],
    "budget_used": 0.4,
    "open_escalations": 0
  }
}
```
