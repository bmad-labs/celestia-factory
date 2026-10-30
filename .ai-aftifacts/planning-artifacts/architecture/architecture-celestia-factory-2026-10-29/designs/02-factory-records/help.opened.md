# `help.opened` — Help Opened

| Item | Value |
| --- | --- |
| Kind | `help.opened` |
| File | `.factory/help/requests.jsonl` |
| Class | log |
| Writer | requester (`celestia help-request open`) |
| Module | `help` |
| Schema | [`P_HELP_OPENED`](P_HELP_OPENED.schema.json); record schema [`help.opened.schema.json`](help.opened.schema.json) |
| Written when | A Help Request opened at one step of the ladder. |
| Read by | The helpers at that step (inbox); the runner's 5-minute clock; the Operations Director. |
| Requirements | FR-15, FR-34, D8 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_HELP_OPENED** |  |  | A Help Request at one step of the ladder (FR-34, D8) |
| `step` | string | Yes | Help ladder step. Values: `lab`, `delivery-manager`, `higher` |
| `helpers` | array of string (agentId) | Yes | Agents asked at this step |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `blocked` | string (text) | Yes | What is blocked |
| `tried` | string (text) | Yes | What the Agent tried |
| `looked` | array of string | Yes | Where it looked and what it found (FR-15); empty is refused |
| `options` | array of string | Yes |  |
| `recommendation` | string (text) | Yes |  |
| `parent_id` | string (uuid7) | No | The moved-up request this one continues |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| `looked` is empty | Refuse: look before asking (FR-15) | `CF101` |

## Examples

### Lab step

```json
{
  "id": "0199a6f0-0100-7000-8000-000000000100",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-dev",
  "kind": "help.opened",
  "request_id": "lab-1-dev:help:0001",
  "step": "lab",
  "helpers": [
    "lab-1-validator"
  ],
  "story_id": "1-2",
  "blocked": "The e2e test for the lock message cannot log in.",
  "tried": "Seed users from fixtures/users.json; all get 401.",
  "looked": [
    "architecture §5 test data: no seed user named",
    "Lab Wiki: no page on test users"
  ],
  "options": [
    "Create a seed user in the test setup",
    "Use the validator's seed user"
  ],
  "recommendation": "Use the validator's seed user, so both checks share one fixture."
}
```

### Moved up to the DM

```json
{
  "id": "0199a6f0-0101-7000-8000-000000000101",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "help.opened",
  "request_id": "runner:help-step:0199a6f0-0100-7000-8000-000000000100",
  "step": "delivery-manager",
  "helpers": [
    "delivery-manager"
  ],
  "story_id": "1-2",
  "blocked": "The e2e test for the lock message cannot log in.",
  "tried": "Seed users from fixtures/users.json; all get 401.",
  "looked": [
    "architecture §5 test data: no seed user named",
    "Lab Wiki: no page on test users"
  ],
  "options": [
    "Create a seed user in the test setup",
    "Use the validator's seed user"
  ],
  "recommendation": "Use the validator's seed user, so both checks share one fixture.",
  "parent_id": "0199a6f0-0100-7000-8000-000000000100"
}
```
