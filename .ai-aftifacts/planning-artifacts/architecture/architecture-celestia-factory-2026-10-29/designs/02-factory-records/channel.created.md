# `channel.created` — Channel Created

| Item | Value |
| --- | --- |
| Kind | `channel.created` |
| File | `.factory/channels/<name>.jsonl; a Lab channel: labs/<lab-id>/channels/<name without lab-<n>->.jsonl (D24)` |
| Class | log |
| Writer | runner, for the creator's command (`celestia channel create`) |
| Module | `talk` |
| Schema | [`P_CHANNEL_CREATED`](P_CHANNEL_CREATED.schema.json); record schema [`channel.created.schema.json`](channel.created.schema.json) |
| Written when | A Channel opened; this is its first line (T3). |
| Read by | Every member; the runner checks membership against it. |
| Requirements | FR-19, T3 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_CHANNEL_CREATED** |  |  | Channel header: the first line of the Channel file (T3) |
| `channel` | string (channelName) | Yes | Channel name: general, interviews, lab-<n>-general, dm-<id-a>-<id-b> (ids sorted). File: .factory/channels/<name>.jsonl, or labs/lab-<n>/channels/ for a Lab channel (D24) |
| `owner` | string (agentId) | Yes | Agent that closes or summarizes old entries |
| `visibility` | string | Yes | public: any Agent may join. Values: `public`, `private` |
| `members` | array of string (agentId) | Yes |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Lab 1 general

```json
{
  "id": "0199a6f0-000d-7000-8000-00000000000d",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "channel.created",
  "request_id": "delivery-manager:channel:lab-1-general",
  "channel": "lab-1-general",
  "owner": "delivery-manager",
  "visibility": "private",
  "members": [
    "delivery-manager",
    "lab-1-dev",
    "lab-1-validator"
  ]
}
```
