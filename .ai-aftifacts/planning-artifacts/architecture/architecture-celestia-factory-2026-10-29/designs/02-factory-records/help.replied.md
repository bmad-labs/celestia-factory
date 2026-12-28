# `help.replied` — Help Replied

| Item | Value |
| --- | --- |
| Kind | `help.replied` |
| File | `.factory/help/requests.jsonl` |
| Class | log |
| Writer | helper (`celestia help-request reply`) |
| Module | `help` |
| Schema | [`P_HELP_REPLIED`](P_HELP_REPLIED.schema.json); record schema [`help.replied.schema.json`](help.replied.schema.json) |
| Written when | A helper answered, said it needs N more minutes, or said it cannot help. |
| Read by | The requester (inbox); the runner's clock (a wait reply resets the step limit to N minutes, a `cannot-help` reply moves the request up at once). |
| Requirements | FR-34 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_HELP_REPLIED** |  |  | A helper answers, says it is working on it, or says it cannot help (never silent) |
| `help_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `reply` | string | Yes | Values: `answer`, `wait`, `cannot-help` |
| `text` | string (text) | Yes |  |
| `wait_minutes` | integer | No | Required for wait |

Conditional rules:

- When `reply` is `wait`: `wait_minutes` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| `reply` is `wait` without `wait_minutes` | Refuse | `CF101` |

## Examples

### Wait reply

```json
{
  "id": "0199a6f0-0013-7000-8000-000000000013",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "help.replied",
  "request_id": "delivery-manager:help-reply:0101-1",
  "help_id": "0199a6f0-0101-7000-8000-000000000101",
  "reply": "wait",
  "text": "Checking with the Architect which fixture is the standard.",
  "wait_minutes": 10
}
```

### Answer

```json
{
  "id": "0199a6f0-0014-7000-8000-000000000014",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "help.replied",
  "request_id": "delivery-manager:help-reply:0101-2",
  "help_id": "0199a6f0-0101-7000-8000-000000000101",
  "reply": "answer",
  "text": "Use the validator's seed user; I asked the PO to add a fixture Story for epic-2."
}
```

### Cannot help

```json
{
  "id": "0199a6f0-0016-7000-8000-000000000016",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-validator",
  "kind": "help.replied",
  "request_id": "lab-1-validator:help-reply:0101-1",
  "help_id": "0199a6f0-0101-7000-8000-000000000101",
  "reply": "cannot-help",
  "text": "I cannot create a user in the test data; the Delivery Manager must decide it."
}
```
