# `agent.turn.done`

| Item | Value |
| --- | --- |
| Method | `agent.turn.done` |
| Command | `celestia turn done` (JSON on stdin; `celestia turn done --help` prints this contract) |
| Description | Say that nothing comes next after this turn, and why. Use it only when no handoff, move, request, Help Request or Escalation is right; the Stop contract then lets the turn end. |
| Group | memory |
| Called by | every Role |
| Handled by | `sessions` · `SessionsController` → `EndTurnUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.turn.done` |
| Schema | [`agent.turn.done.schema.json`](agent.turn.done.schema.json) |
| Requirements | AD-26, FR-34 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `reason` | string | Yes | Why nothing comes next, in your own words |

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

### Nothing comes next

**Command**

```sh
celestia turn done <<'JSON'
{"request_id": "review-lead:turn:0001", "reason": "The DM's message was a thank-you; no PR waits for my review."}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.turn.done", "params": {"request_id": "review-lead:turn:0001", "reason": "The DM's message was a thank-you; no PR waits for my review."}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0101-7000-8000-000000000101"
  }
}
```
