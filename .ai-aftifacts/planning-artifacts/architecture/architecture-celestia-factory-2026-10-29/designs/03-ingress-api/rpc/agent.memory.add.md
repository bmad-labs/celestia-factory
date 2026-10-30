# `agent.memory.add`

| Item | Value |
| --- | --- |
| Method | `agent.memory.add` |
| Command | `celestia memory add` (JSON on stdin; `celestia memory add --help` prints this contract) |
| Description | Add a short lasting note to your Agent Memory; it loads at every session start. |
| Group | memory |
| Called by | every Role |
| Handled by | `memory` · `MemoryController` → `AddMemoryUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.memory.add` |
| Schema | [`agent.memory.add.schema.json`](agent.memory.add.schema.json) |
| Requirements | FR-36 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `topic` | string | Yes | One- to three-word topic |
| `text` | string (text) | Yes |  |
| `evidence` | array (refs) | No | Decision Record, issue or merged PR behind a lesson |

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
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Add

**Command**

```sh
celestia memory add <<'JSON'
{"request_id": "review-lead:memory:0003", "topic": "error messages", "text": "Labs often return raw exception text to the UI; check every new error path."}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.memory.add", "params": {"request_id": "review-lead:memory:0003", "topic": "error messages", "text": "Labs often return raw exception text to the UI; check every new error path."}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0500-7000-8000-000000000500"
  }
}
```
