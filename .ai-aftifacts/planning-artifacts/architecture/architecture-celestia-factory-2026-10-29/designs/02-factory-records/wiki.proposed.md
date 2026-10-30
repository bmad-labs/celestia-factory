# `wiki.proposed` — Wiki Proposed

| Item | Value |
| --- | --- |
| Kind | `wiki.proposed` |
| File | `.factory/wiki-proposals/index.jsonl` |
| Class | log |
| Writer | any Agent (`celestia wiki propose`) |
| Module | `knowledge` |
| Schema | [`P_WIKI_PROPOSED`](P_WIKI_PROPOSED.schema.json); record schema [`wiki.proposed.schema.json`](wiki.proposed.schema.json) |
| Written when | A Wiki Proposal file waits for the Librarian (FR-22). |
| Read by | The Operations Director at each wake. |
| Requirements | FR-22, FR-36 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_WIKI_PROPOSED** |  |  | A Wiki Proposal for the Librarian (FR-22) |
| `proposal_path` | string | Yes | wiki-proposals/<id>.md |
| `topic` | string | Yes |  |
| `evidence` | array (refs) | No | Decision Record, user issue or merged PR (a lesson needs one) |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### DM proposal

```json
{
  "id": "0199a6f0-0600-7000-8000-000000000600",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "wiki.proposed",
  "request_id": "delivery-manager:wiki-propose:test-users",
  "proposal_path": "wiki-proposals/test-users.md",
  "topic": "test users",
  "evidence": [
    "https://github.com/tannt/shop/pull/42"
  ]
}
```
