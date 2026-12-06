# `obligation.overdue` — Obligation Overdue

| Item | Value |
| --- | --- |
| Kind | `obligation.overdue` |
| File | `.factory/obligations.jsonl` |
| Class | log |
| Writer | runner (the obligation sweep, every loop) |
| Module | `clocks` |
| Schema | [`P_OBLIGATION_OVERDUE`](P_OBLIGATION_OVERDUE.schema.json); record schema [`obligation.overdue.schema.json`](obligation.overdue.schema.json) |
| Written when | An obligation passed its deadline and the runner rang its owner again, raised a health problem, or opened an Escalation (AD-26). |
| Read by | The owner (through the ring); the Operations Director (health); the User (Escalation). |
| Requirements | AD-26, FR-27, FR-17 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_OBLIGATION_OVERDUE** |  |  | An obligation passed its deadline and the runner acted on it: a ring again, a health problem, or an Escalation (AD-26) |
| `obligation` | string | Yes | The obligation key, e.g. `item:<inbox item id>` or `run:<story id>:<state>:<record id>` |
| `owner` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
| `opened_by` | string | Yes | Id of the record that opened the obligation |
| `deadline` | string | Yes | When the obligation fell due |
| `action` | string | Yes | What the runner did: rang the owner again, raised one `obligation-overdue` health problem, or opened one Escalation. Values: `rering`, `health`, `escalation` |
| `attempt` | integer | Yes | Rings so far for this obligation, the current one included |
| `story_id` | string | No |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### DM did not decide after a validation pass

```json
{
  "id": "0199a6f0-0103-7000-8000-000000000103",
  "time": "2026-12-07T09:15:00Z",
  "agent": "runner",
  "kind": "obligation.overdue",
  "request_id": "runner:obligation:run:todo-cli.1:validating:0199a6f0-0042:1",
  "obligation": "run:todo-cli.1:validating:0199a6f0-0042",
  "owner": "delivery-manager",
  "opened_by": "0199a6f0-0042-7000-8000-000000000042",
  "deadline": "2026-12-07T09:10:00Z",
  "action": "rering",
  "attempt": 1,
  "story_id": "todo-cli.1"
}
```
