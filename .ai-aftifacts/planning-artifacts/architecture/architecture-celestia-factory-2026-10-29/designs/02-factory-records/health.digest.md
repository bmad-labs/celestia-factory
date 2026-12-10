# `health.digest` — Health Digest

| Item | Value |
| --- | --- |
| Kind | `health.digest` |
| File | `.factory/health.jsonl` |
| Class | log |
| Writer | runner |
| Module | `clocks` |
| Schema | [`P_HEALTH`](P_HEALTH.schema.json); record schema [`health.digest.schema.json`](health.digest.schema.json) |
| Written when | The 15-minute health script ran (FR-27). |
| Read by | The DM (inbox, only on a problem). |
| Requirements | FR-27 |

## Fields

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| **Envelope** |  |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` |  | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` |  | string (date) | Yes | When the writer appended it |
| `agent` |  | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` |  | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` |  | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_HEALTH** |  |  |  | The 15-minute health digest (FR-27) |
| `ok` |  | boolean | Yes |  |
| `problems` |  | array of object | Yes |  |
|  | `check` | string | Yes | Values: `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `blocked-session`, `hung-session`, `health-problem`, `stuck-review`, `obligation-overdue`, `deaf-session`, `claude-login` |
|  | `subject` | string | Yes |  |
|  | `detail` | string | Yes |  |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Stuck Lab

```json
{
  "id": "0199a6f0-002e-7000-8000-00000000002e",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "health.digest",
  "request_id": "runner:health:2026-11-02T09:15",
  "ok": false,
  "problems": [
    {
      "check": "stale-claim",
      "subject": "1-3",
      "detail": "claimed 50 minutes ago; no building move"
    }
  ]
}
```
