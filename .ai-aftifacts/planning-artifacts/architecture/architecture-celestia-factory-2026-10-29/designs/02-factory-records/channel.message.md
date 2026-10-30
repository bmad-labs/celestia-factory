# `channel.message` — Channel Message

| Item | Value |
| --- | --- |
| Kind | `channel.message` |
| File | `.factory/channels/<name>.jsonl; a Lab channel: labs/<lab-id>/channels/<name without lab-<n>->.jsonl (D24)` |
| Class | log |
| Writer | runner, for `celestia channel post`; for `dm-*`, from the `PostToolUse` hook |
| Module | `talk, observing` |
| Schema | [`P_CHANNEL_MESSAGE`](P_CHANNEL_MESSAGE.schema.json); record schema [`channel.message.schema.json`](channel.message.schema.json) |
| Written when | A message was posted to a Channel, or a SendMessage was delivered. |
| Read by | The receivers (through their inbox); the Operations Director. |
| Requirements | FR-19, FR-24, AD-3 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_CHANNEL_MESSAGE** |  |  | One message in a Channel (AD-3, FR-19) |
| `channel` | string (channelName) | Yes | Channel name: general, interviews, lab-<n>-general, dm-<id-a>-<id-b> (ids sorted). File: .factory/channels/<name>.jsonl, or labs/lab-<n>/channels/ for a Lab channel (D24) |
| `from` | string (agentId) | Yes | Sender; equals agent for runner writes, set by the runner for dm-* records |
| `to` | array of string (agentId) | Yes | Receivers |
| `topic` | string | Yes | Short topic; interview for FR-24 interviews |
| `status` | string | Yes | Values: `open`, `answered`, `closed` |
| `text` | string (text) | Yes |  |
| `refs` | array (refs) | No | Paths or links, only when the entry is about a file; file content is never pasted |
| `via` | string | Yes | celestia channel post, or SendMessage seen by the PostToolUse hook. Values: `channel-post`, `send-message` |
| `reply_to` | string (uuid7) | No | Message this one answers |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Group post

```json
{
  "id": "0199a6f0-000f-7000-8000-00000000000f",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-dev",
  "kind": "channel.message",
  "request_id": "lab-1-dev:post:0012",
  "channel": "lab-1-general",
  "from": "lab-1-dev",
  "to": [
    "lab-1-validator"
  ],
  "topic": "test data",
  "status": "open",
  "text": "Which seed user do your holdout runs log in with? I need the same one for my e2e test.",
  "via": "channel-post"
}
```

### SendMessage seen by the hook

```json
{
  "id": "0199a6f0-0010-7000-8000-000000000010",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "channel.message",
  "request_id": "runner:dm:1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e:0031",
  "channel": "dm-delivery-manager-review-lead",
  "from": "delivery-manager",
  "to": [
    "review-lead"
  ],
  "topic": "PR 42",
  "status": "open",
  "text": "Finding 3 asks for a new audit table; the Story does not cover audit. Can we move it to a new Story?",
  "via": "send-message"
}
```
