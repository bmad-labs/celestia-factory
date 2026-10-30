# `agent.contacts.set`

| Item | Value |
| --- | --- |
| Method | `agent.contacts.set` |
| Command | `celestia contacts set` (JSON on stdin; `celestia contacts set --help` prints this contract) |
| Description | Delivery Manager only: replace whom each Agent may message with SendMessage. |
| Group | talk |
| Called by | `delivery-manager` |
| Handled by | `talk` · `TalkController` → `SetContactsUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.contacts.set` |
| Schema | [`agent.contacts.set.schema.json`](agent.contacts.set.schema.json) |
| Requirements | AD-3 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `contacts` | object | Yes |  |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `path` | string | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Not the Delivery Manager |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Lab 1

**Command**

```sh
celestia contacts set <<'JSON'
{"request_id": "delivery-manager:contacts:epic-1", "contacts": {"lab-1-dev": ["lab-1-validator", "delivery-manager"], "lab-1-validator": ["lab-1-dev", "delivery-manager"]}}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.contacts.set", "params": {"request_id": "delivery-manager:contacts:epic-1", "contacts": {"lab-1-dev": ["lab-1-validator", "delivery-manager"], "lab-1-validator": ["lab-1-dev", "delivery-manager"]}}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "path": "contacts.json"
  }
}
```
