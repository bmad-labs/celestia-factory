# `agent.channel.create`

| Item | Value |
| --- | --- |
| Method | `agent.channel.create` |
| Command | `celestia channel create` (JSON on stdin; `celestia channel create --help` prints this contract) |
| Description | Open a group Channel with its members; you become its owner. |
| Group | talk |
| Called by | every Role |
| Handled by | `talk` · `TalkController` → `CreateChannelUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.channel.create` |
| Schema | [`agent.channel.create.schema.json`](agent.channel.create.schema.json) |
| Requirements | FR-19, T3 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `channel` | string (channelName) | Yes | Channel name: general, interviews, lab-<n>-general, dm-<id-a>-<id-b> (ids sorted). File: .factory/channels/<name>.jsonl, or labs/lab-<n>/channels/ for a Lab channel (D24) |
| `visibility` | string | Yes | Values: `public`, `private` |
| `members` | array of string (agentId) | Yes |  |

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
| refused | CF302 | `STATE_MOVE_INVALID` | A Channel with this name exists |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Lab channel

**Command**

```sh
celestia channel create <<'JSON'
{"request_id": "delivery-manager:channel:lab-1-general", "channel": "lab-1-general", "visibility": "private", "members": ["delivery-manager", "lab-1-dev", "lab-1-validator"]}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.channel.create", "params": {"request_id": "delivery-manager:channel:lab-1-general", "channel": "lab-1-general", "visibility": "private", "members": ["delivery-manager", "lab-1-dev", "lab-1-validator"]}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-000b-7000-8000-00000000000b"
  }
}
```
