# `runner.sleep` — Runner Sleep

| Item | Value |
| --- | --- |
| Kind | `runner.sleep` |
| File | `.factory/runner/sleeps.jsonl` |
| Class | log |
| Writer | runner |
| Module | `sessions` |
| Schema | [`P_SLEEP`](P_SLEEP.schema.json); record schema [`runner.sleep.schema.json`](runner.sleep.schema.json) |
| Written when | The runner saw a wall-clock gap over 60 seconds (AD-12). |
| Read by | Every runner clock skips the interval. |
| Requirements | AD-12 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_SLEEP** |  |  | A wall-clock gap the runner logged as sleep (AD-12) |
| `from` | string (date) | Yes | ISO-8601 UTC |
| `to` | string (date) | Yes | ISO-8601 UTC |
| `seconds` | integer | Yes |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Night sleep

```json
{
  "id": "0199a6f0-0030-7000-8000-000000000030",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "runner.sleep",
  "request_id": "runner:sleep:2026-11-01T23:10",
  "from": "2026-11-01T23:10:00Z",
  "to": "2026-11-02T07:02:00Z",
  "seconds": 28320
}
```
