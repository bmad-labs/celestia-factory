# `agent.board.status`

| Item | Value |
| --- | --- |
| Method | `agent.board.status` |
| Command | `celestia board status` (JSON on stdin; `celestia board status --help` prints this contract) |
| Description | Delivery Manager only: set one Story's status column on the Progress Board. The runner writes it. |
| Group | story |
| Called by | `delivery-manager` |
| Handled by | `delivery` · `DeliveryController` → `ExecuteRequestUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.board.status` |
| Schema | [`agent.board.status.schema.json`](agent.board.status.schema.json) |
| Requirements | FR-6, D15 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `story_id` | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `board_status` | string | Yes |  |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `state` | string | Yes | Values: `accepted`, `done`, `refused` |
| `outcome` | string | No | Set when done |
| `code` | string (errorCode) | No | Factory code (01-project-structure/error-codes.md) |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Not the Delivery Manager |
| refused | CF411 | `UNKNOWN_STORY` | Unknown Story |
| failed | CF601 | `RUNNER_UNAVAILABLE` | The runner does not answer; run the command again in a minute |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |
| failed | CF611 | `COMMAND_NOT_BUILT` | This command is not built yet |

## Examples

### In review

**Command**

```sh
celestia board status <<'JSON'
{"request_id": "delivery-manager:board:1-2:in-review", "story_id": "1-2", "board_status": "In review"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.board.status", "params": {"request_id": "delivery-manager:board:1-2:in-review", "story_id": "1-2", "board_status": "In review"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Accepted; the outcome comes to your inbox",
  "data": {
    "request_record_id": "0199a6f0-0033-7000-8000-000000000033",
    "state": "accepted"
  }
}
```
