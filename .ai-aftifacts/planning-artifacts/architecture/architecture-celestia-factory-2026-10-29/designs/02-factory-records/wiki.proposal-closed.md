# `wiki.proposal-closed` — Wiki Proposal Closed

| Item | Value |
| --- | --- |
| Kind | `wiki.proposal-closed` |
| File | `.factory/wiki-proposals/index.jsonl` |
| Class | log |
| Writer | Librarian (`celestia wiki write`, `celestia wiki decline`) |
| Module | `knowledge` |
| Schema | [`P_WIKI_CLOSED`](P_WIKI_CLOSED.schema.json); record schema [`wiki.proposal-closed.schema.json`](wiki.proposal-closed.schema.json) |
| Written when | The Librarian merged or declined a Wiki Proposal. |
| Read by | The proposer; the next Wiki publish (D17). |
| Requirements | FR-22, D17 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_WIKI_CLOSED** |  |  | The Librarian merged or declined a proposal |
| `proposal_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `result` | string | Yes | Values: `merged`, `declined` |
| `page` | string | No | Wiki page that took the content |
| `reason` | string | No |  |

Conditional rules:

- When `result` is `merged`: `page` required.
- When `result` is `declined`: `reason` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Merged

```json
{
  "id": "0199a6f0-002d-7000-8000-00000000002d",
  "time": "2026-11-02T09:00:00Z",
  "agent": "operations-director",
  "kind": "wiki.proposal-closed",
  "request_id": "operations-director:wiki-close:0199a6f0-0600-7000-8000-000000000600",
  "proposal_id": "0199a6f0-0600-7000-8000-000000000600",
  "result": "merged",
  "page": "testing/test-users.md"
}
```
