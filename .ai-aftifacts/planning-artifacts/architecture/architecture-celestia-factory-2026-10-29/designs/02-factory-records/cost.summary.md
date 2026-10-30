# `cost.summary` — Cost Summary

| Item | Value |
| --- | --- |
| Kind | `cost.summary` |
| File | `.factory/runs/<story-id>/cost.jsonl` |
| Class | log |
| Writer | runner |
| Module | `metering` |
| Schema | [`P_COST_SUMMARY`](P_COST_SUMMARY.schema.json); record schema [`cost.summary.schema.json`](cost.summary.schema.json) |
| Written when | The Story merged; the runner wrote its full cost (AD-13). |
| Read by | The Operations Director's daily review; SM-6. |
| Requirements | FR-23, SM-6 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_COST_SUMMARY** |  |  | Cost of one merged Story, compared by the Operations Director (FR-23) |
| `story_id` | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `total_usd` | number (usd) | Yes | List-price USD (AD-13) |
| `by_role` | object | Yes |  |
| `shared_overhead_usd` | number (usd) | No | DM, PO, Architect, Operations Director share for the Story's days |
| `lab_loops` | integer | Yes |  |
| `review_cycles` | integer | Yes |  |
| `profiles` | object | Yes |  |
| `changed_lines` | integer | Yes |  |
| `changed_files` | integer | Yes |  |
| `story_kind` | string | Yes | Story kind (AD-6). Values: `feature`, `fix`, `setup` |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Story 1-2

```json
{
  "id": "0199a6f0-0022-7000-8000-000000000022",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "cost.summary",
  "request_id": "runner:cost-summary:1-2",
  "story_id": "1-2",
  "total_usd": 9.12,
  "by_role": {
    "dev": 4.02,
    "validator": 1.95,
    "review-lead": 2.1
  },
  "shared_overhead_usd": 1.05,
  "lab_loops": 2,
  "review_cycles": 1,
  "profiles": {
    "dev": "claude-sonnet-5-5 / high / 500K",
    "validator": "claude-sonnet-5-5 / medium / 1M",
    "review-lead": "claude-opus-5-5 / high / 1M"
  },
  "changed_lines": 212,
  "changed_files": 7,
  "story_kind": "feature"
}
```
