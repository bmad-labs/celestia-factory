# `agent.channel.post`

| Item | Value |
| --- | --- |
| Method | `agent.channel.post` |
| Command | `celestia channel post` (JSON on stdin; `celestia channel post --help` prints this contract) |
| Description | Post a message to a Channel you belong to. Point to files with refs; never paste file content. |
| Group | talk |
| Called by | every Role |
| Handled by | `talk` · `TalkController` → `PostToChannelUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.channel.post` |
| Schema | [`agent.channel.post.schema.json`](agent.channel.post.schema.json) |
| Requirements | FR-19, FR-24 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `channel` | string (channelName) | Yes | Channel name: general, interviews, lab-<n>-general, dm-<id-a>-<id-b> (ids sorted). File: .factory/channels/<name>.jsonl, or labs/lab-<n>/channels/ for a Lab channel (D24) |
| `to` | array of string (agentId) | Yes |  |
| `topic` | string | Yes |  |
| `text` | string (text) | Yes |  |
| `refs` | array (refs) | No | Paths or links, only when the entry is about a file; file content is never pasted |
| `reply_to` | string (uuid7) | No | UUIDv7, lower-case hex; sorts by time |
| `status` | string | No | Values: `open`, `answered`, `closed` |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `delivered_to` | array of string (agentId) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| invalid | CF102 | `RECORD_UNKNOWN` | No such Channel |
| refused | CF205 | `NOT_CHANNEL_MEMBER` | You are not a member |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Post

**Command**

```sh
celestia channel post <<'JSON'
{"request_id": "lab-1-dev:post:0012", "channel": "lab-1-general", "to": ["lab-1-validator"], "topic": "test data", "text": "Which seed user do your holdout runs log in with?"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.channel.post", "params": {"request_id": "lab-1-dev:post:0012", "channel": "lab-1-general", "to": ["lab-1-validator"], "topic": "test data", "text": "Which seed user do your holdout runs log in with?"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-000d-7000-8000-00000000000d",
    "delivered_to": [
      "lab-1-validator"
    ]
  }
}
```

### Not a member

**Command**

```sh
celestia channel post <<'JSON'
{"request_id": "lab-2-dev:post:0001", "channel": "lab-1-general", "to": ["lab-1-dev"], "topic": "hi", "text": "hello"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.channel.post", "params": {"request_id": "lab-2-dev:post:0001", "channel": "lab-1-general", "to": ["lab-1-dev"], "topic": "hi", "text": "hello"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF205",
  "message": "You are not a member of this Channel; ask its owner to add you"
}
```
