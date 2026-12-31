# `inbox.item` — Inbox Item

| Item | Value |
| --- | --- |
| Kind | `inbox.item` |
| File | `.factory/<agent-dir>/inbox.jsonl` |
| Class | log |
| Writer | runner (for the sender's command, or its own notice) |
| Module | `talk, help, story, sessions, clocks, delivery` |
| Schema | [`P_INBOX_ITEM`](P_INBOX_ITEM.schema.json); record schema [`inbox.item.schema.json`](inbox.item.schema.json) |
| Written when | Work or a notice waits for one Agent (D10). |
| Read by | The owner, through `celestia inbox`; the runner's re-wake check. |
| Requirements | FR-34, AD-12, D10 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_INBOX_ITEM** |  |  | Work or a notice waiting for one Agent (D10). Points to the record; never copies it |
| `to` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
| `item` | string | Yes | What waits. Values: `message`, `help`, `help-reply`, `escalation-answer`, `request-outcome`, `build-result`, `story-dispatch`, `verdict`, `notice`, `daily-review`, `health`, `interview`, `user-reply`, `user-review`, `review-reply`, `user-issue` |
| `ref` | string | Yes | Record id or path the item points to |
| `summary` | string | Yes | One line for the Agent |
| `session_id` | string | No | The session a notice was written for. Required when the notice text is a shutdown; a resumed session ignores a notice whose session_id is not its own (AD-1, RD-4) |
| `text` | string | No | The User's own words for a `user-reply`, `user-review` or `user-issue` item, as written on GitHub, cut at 4000 characters; `ref` keeps the link (CAP-11) |
| `detail` | string | No | On the Delivery Manager's item about a red check: the failing check's summary and the last lines of its output; `ref` keeps the check link (Story 9.12). On the Operations Director's `daily-review` item: the list of open shared PRs that wait to merge. Cut at 4000 characters |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Help reply waiting

```json
{
  "id": "0199a6f0-0700-7000-8000-000000000700",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-validator",
  "kind": "inbox.item",
  "request_id": "lab-1-validator:inbox:help-0100",
  "to": "lab-1-dev",
  "item": "help-reply",
  "ref": "0199a6f0-0100-7000-8000-000000000100",
  "summary": "Sucrose answered your question about the test database."
}
```

### Runner notice

```json
{
  "id": "0199a6f0-000b-7000-8000-00000000000b",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "inbox.item",
  "request_id": "runner:notice:pause:2026-11-02T09:00",
  "to": "lab-1-dev",
  "item": "notice",
  "ref": "control.json",
  "summary": "The Factory is pausing: finish your current step, then wait."
}
```
