# `lab.created` — Lab Created

| Item | Value |
| --- | --- |
| Kind | `lab.created` |
| File | `.factory/labs.jsonl` |
| Class | log |
| Writer | runner, on the DM's `lab-create` |
| Module | `delivery` |
| Schema | [`P_LAB_CREATED`](P_LAB_CREATED.schema.json); record schema [`lab.created.schema.json`](lab.created.schema.json) |
| Written when | A Lab slot opened with the names the DM generated (D14). |
| Read by | Every Agent (display names); history keeps the names per slot. |
| Requirements | FR-37, AD-20, D14 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_LAB_CREATED** |  |  | A Lab slot opens with generated names (FR-37, D14) |
| `lab_id` | string (labId) | Yes | Lab slot id, never reused in a project |
| `work_unit` | string (workUnit) | Yes | Work unit id: epic-<N> or spec-<slug> (the Factory's Epic) |
| `term_set` | string | Yes |  |
| `lab_name` | string | Yes |  |
| `dev_name` | string | Yes |  |
| `validator_name` | string | Yes |  |
| `port_base` | integer | Yes | 4000 + 100 * n (AD-20) |
| `dev_pronouns` | string | No | Pronouns of the Dev Agent name, as the Lab naming prompt returned them, for example `he/him`; absent reads `they/them` (CAP-10) |
| `validator_pronouns` | string | No | Pronouns of the App Validator name, as the Lab naming prompt returned them, for example `he/him`; absent reads `they/them` (CAP-10) |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| A name was used before in the project | Refuse | `CF407` |

## Examples

### Lab 2 for epic-2

```json
{
  "id": "0199a6f0-002a-7000-8000-00000000002a",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "lab.created",
  "request_id": "runner:lab-create:lab-2",
  "lab_id": "lab-2",
  "work_unit": "epic-2",
  "term_set": "teyvat",
  "lab_name": "Liyue",
  "dev_name": "Keqing",
  "validator_name": "Ganyu",
  "port_base": 4200
}
```
