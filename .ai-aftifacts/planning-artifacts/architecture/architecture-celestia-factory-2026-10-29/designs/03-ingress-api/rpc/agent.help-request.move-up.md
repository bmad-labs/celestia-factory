# `agent.help-request.move-up`

| Item | Value |
| --- | --- |
| Method | `agent.help-request.move-up` |
| Command | `celestia help-request move-up` (JSON on stdin; `celestia help-request move-up --help` prints this contract) |
| Description | Move your own Help Request up a step now, because the helper said it cannot help. |
| Group | help |
| Called by | every Role |
| Handled by | `help` · `HelpController` → `MoveHelpUpUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.help-request.move-up` |
| Schema | [`agent.help-request.move-up.schema.json`](agent.help-request.move-up.schema.json) |
| Requirements | FR-34, D8 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `help_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `moved_to` | string | Yes | Help ladder step. Values: `lab`, `delivery-manager`, `higher` |
| `next_help_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF303 | `NOT_OWNER` | Not your request |
| refused | CF302 | `STATE_MOVE_INVALID` | The request is no longer open |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Move

**Command**

```sh
celestia help-request move-up <<'JSON'
{"request_id": "lab-1-dev:help-move:0100", "help_id": "0199a6f0-0100-7000-8000-000000000100"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.help-request.move-up", "params": {"request_id": "lab-1-dev:help-move:0100", "help_id": "0199a6f0-0100-7000-8000-000000000100"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "moved_to": "delivery-manager",
    "next_help_id": "0199a6f0-0101-7000-8000-000000000101"
  }
}
```
