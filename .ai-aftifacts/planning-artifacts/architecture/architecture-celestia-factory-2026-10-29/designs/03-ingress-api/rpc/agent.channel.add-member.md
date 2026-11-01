# `agent.channel.add-member`

| Item | Value |
| --- | --- |
| Method | `agent.channel.add-member` |
| Command | `celestia channel add-member` (JSON on stdin; `celestia channel add-member --help` prints this contract) |
| Description | Add a member to a Channel you own, or join a public Channel yourself. |
| Group | talk |
| Called by | every Role |
| Handled by | `talk` · `TalkController` → `AddChannelMemberUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.channel.add-member` |
| Schema | [`agent.channel.add-member.schema.json`](agent.channel.add-member.schema.json) |
| Requirements | FR-19, T3 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `channel` | string (channelName) | Yes | Channel name: general, interviews, lab-<n>-general, dm-<id-a>-<id-b> (ids sorted). File: .factory/channels/<name>.jsonl, or labs/lab-<n>/channels/ for a Lab channel (D24) |
| `member` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |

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
| invalid | CF102 | `RECORD_UNKNOWN` | No such Channel |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Only the owner may add another Agent; anyone may join a public Channel |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Join general

**Command**

```sh
celestia channel add-member <<'JSON'
{"request_id": "architect:channel-join:general", "channel": "general", "member": "architect"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.channel.add-member", "params": {"request_id": "architect:channel-join:general", "channel": "general", "member": "architect"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-000c-7000-8000-00000000000c"
  }
}
```
