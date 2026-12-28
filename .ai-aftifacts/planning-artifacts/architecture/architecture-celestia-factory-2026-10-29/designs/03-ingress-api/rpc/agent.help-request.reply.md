# `agent.help-request.reply`

| Item | Value |
| --- | --- |
| Method | `agent.help-request.reply` |
| Command | `celestia help-request reply` (JSON on stdin; `celestia help-request reply --help` prints this contract) |
| Description | Answer a Help Request you were asked, say you are on it and how many minutes you need, or say you cannot help. Never stay silent. |
| Group | help |
| Called by | every Role |
| Handled by | `help` · `HelpController` → `ReplyHelpUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.help-request.reply` |
| Schema | [`agent.help-request.reply.schema.json`](agent.help-request.reply.schema.json) |
| Requirements | FR-34 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `help_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `reply` | string | Yes | `answer` closes the request. `wait` keeps it at your step for `wait_minutes`. `cannot-help` moves it up to the next step at once. Values: `answer`, `wait`, `cannot-help` |
| `text` | string (text) | Yes |  |
| `wait_minutes` | integer | No |  |

Conditional rules:

- When `reply` is `wait`: `wait_minutes` required.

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
| invalid | CF102 | `RECORD_UNKNOWN` | No such Help Request |
| refused | CF201 | `ROLE_NOT_ALLOWED` | You are not a helper of this step |
| refused | CF302 | `STATE_MOVE_INVALID` | The request is no longer open |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Wait

**Command**

```sh
celestia help-request reply <<'JSON'
{"request_id": "delivery-manager:help-reply:0101-1", "help_id": "0199a6f0-0101-7000-8000-000000000101", "reply": "wait", "text": "Checking with the Architect.", "wait_minutes": 10}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.help-request.reply", "params": {"request_id": "delivery-manager:help-reply:0101-1", "help_id": "0199a6f0-0101-7000-8000-000000000101", "reply": "wait", "text": "Checking with the Architect.", "wait_minutes": 10}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0015-7000-8000-000000000015"
  }
}
```

### Cannot help

**Command**

```sh
celestia help-request reply <<'JSON'
{"request_id": "lab-1-validator:help-reply:0101-1", "help_id": "0199a6f0-0101-7000-8000-000000000101", "reply": "cannot-help", "text": "I cannot create a user in the test data; the Delivery Manager must decide it."}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.help-request.reply", "params": {"request_id": "lab-1-validator:help-reply:0101-1", "help_id": "0199a6f0-0101-7000-8000-000000000101", "reply": "cannot-help", "text": "I cannot create a user in the test data; the Delivery Manager must decide it."}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0016-7000-8000-000000000016"
  }
}
```
