# `decision.recorded` — Decision Recorded

| Item | Value |
| --- | --- |
| Kind | `decision.recorded` |
| File | `.factory/decisions.jsonl` |
| Class | log |
| Writer | the Agent that heard the User (`celestia decision record`) |
| Module | `help` |
| Schema | [`P_DECISION`](P_DECISION.schema.json); record schema [`decision.recorded.schema.json`](decision.recorded.schema.json) |
| Written when | The User approved or answered in words; this record is the only approval that counts (FR-18). |
| Read by | The runner (merge preconditions for a grade the User approves, split approval); every Agent; the User sees the posted copy. |
| Requirements | FR-5, FR-18, AD-14 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_DECISION** |  |  | Decision Record: the User's own words, the only User approval (FR-18) |
| `subject` | string | Yes | What was approved or answered. Values: `split`, `new-epic`, `silver-pr`, `escalation`, `blueprint-reading` |
| `question` | string | Yes |  |
| `user_words` | string | Yes | Exactly what the User said |
| `where` | string | Yes | Link to the GitHub comment or review, or session id + turn |
| `escalation_id` | string (uuid7) | No | UUIDv7, lower-case hex; sorts by time |
| `pr` | integer (prNumber) | No | GitHub pull request number; required when a split or new-epic approval covers a Plan PR |
| `sha` | string (sha) | No | silver-pr: the graded SHA the approval covers; split or new-epic: the Plan PR head SHA |
| `work_unit` | string (workUnit) | No | split or new-epic |
| `approves` | boolean | No | False when the answer refuses, asks for changes or answers something else; absent on a record from before this field, which approves |
| `copy_url` | string (url) | Yes | The copy posted on the issue or PR |

Conditional rules:

- When `subject` is `silver-pr`: `pr`, `sha` required.
- When `subject` is `split` or `new-epic`: `work_unit`, `pr`, `sha` required.
- When `subject` is `escalation`: `escalation_id` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| `subject` is `silver-pr` without `sha` | Refuse: an approval covers one SHA | `CF101` |

## Examples

### Answer on an issue

```json
{
  "id": "0199a6f0-0300-7000-8000-000000000300",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "decision.recorded",
  "request_id": "delivery-manager:decision:57",
  "subject": "escalation",
  "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?",
  "user_words": "unlock after 15 min is fine",
  "where": "https://github.com/tannt/shop/issues/57#issuecomment-2001",
  "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
  "copy_url": "https://github.com/tannt/shop/issues/57#issuecomment-2002"
}
```

### Silver PR approval

```json
{
  "id": "0199a6f0-001b-7000-8000-00000000001b",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "decision.recorded",
  "request_id": "delivery-manager:decision:pr-43",
  "subject": "silver-pr",
  "question": "PR 43 touches payments (always review). Merge it?",
  "user_words": "yes",
  "where": "https://github.com/tannt/shop/pull/43#pullrequestreview-3001",
  "pr": 43,
  "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
  "approves": true,
  "copy_url": "https://github.com/tannt/shop/pull/43#issuecomment-3002"
}
```
