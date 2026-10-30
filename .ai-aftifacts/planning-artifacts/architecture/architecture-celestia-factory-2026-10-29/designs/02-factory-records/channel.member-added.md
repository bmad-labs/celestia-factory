# `channel.member-added` — Channel Member Added

| Item | Value |
| --- | --- |
| Kind | `channel.member-added` |
| File | `.factory/channels/<name>.jsonl; a Lab channel: labs/<lab-id>/channels/<name without lab-<n>->.jsonl (D24)` |
| Class | log |
| Writer | runner, for the owner's or joiner's command (`celestia channel add-member`) |
| Module | `talk` |
| Schema | [`P_CHANNEL_MEMBER`](P_CHANNEL_MEMBER.schema.json); record schema [`channel.member-added.schema.json`](channel.member-added.schema.json) |
| Written when | An Agent joined a Channel. |
| Read by | Every member. |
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
| **P_CHANNEL_MEMBER** |  |  | One Agent joins a Channel |
| `channel` | string (channelName) | Yes | Channel name: general, interviews, lab-<n>-general, dm-<id-a>-<id-b> (ids sorted). File: .factory/channels/<name>.jsonl, or labs/lab-<n>/channels/ for a Lab channel (D24) |
| `member` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Architect joins general

```json
{
  "id": "0199a6f0-000e-7000-8000-00000000000e",
  "time": "2026-11-02T09:00:00Z",
  "agent": "architect",
  "kind": "channel.member-added",
  "request_id": "architect:channel-join:general",
  "channel": "general",
  "member": "architect"
}
```
