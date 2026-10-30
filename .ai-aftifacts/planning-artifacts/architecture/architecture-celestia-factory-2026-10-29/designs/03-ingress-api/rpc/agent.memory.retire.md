# `agent.memory.retire`

| Item | Value |
| --- | --- |
| Method | `agent.memory.retire` |
| Command | `celestia memory retire` (JSON on stdin; `celestia memory retire --help` prints this contract) |
| Description | Retire one of your own memory notes that no longer holds. |
| Group | memory |
| Called by | every Role |
| Handled by | `memory` · `MemoryController` → `RetireMemoryUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.memory.retire` |
| Schema | [`agent.memory.retire.schema.json`](agent.memory.retire.schema.json) |
| Requirements | FR-36 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `retires` | string (uuid7) | Yes | Record id of your memory.added note |
| `reason` | string (text) | Yes |  |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF303 | `NOT_OWNER` | The note belongs to another Agent |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Retire

**Command**

```sh
celestia memory retire <<'JSON'
{"request_id": "review-lead:memory:0009", "retires": "0199a6f0-0500-7000-8000-000000000500", "reason": "The quality contract now has a lint rule for it."}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.memory.retire", "params": {"request_id": "review-lead:memory:0009", "retires": "0199a6f0-0500-7000-8000-000000000500", "reason": "The quality contract now has a lint rule for it."}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0005-7000-8000-000000000005"
  }
}
```
