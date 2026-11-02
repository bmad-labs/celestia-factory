# `guard.alert` — Guard Alert

| Item | Value |
| --- | --- |
| Kind | `guard.alert` |
| File | `.factory/alerts.jsonl` |
| Class | log |
| Writer | runner, from a hook report |
| Module | `observing` |
| Schema | [`P_ALERT`](P_ALERT.schema.json); record schema [`guard.alert.schema.json`](guard.alert.schema.json) |
| Written when | A hook denied a call (AD-9, AD-10, D12), or a runtime redeploy did not converge (AD-22). |
| Read by | The DM (holdout alerts); the Operations Director. |
| Requirements | AD-9, AD-10, D12 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_ALERT** |  |  | A guard fired, or a runtime redeploy did not converge (AD-9, AD-10, D12, AD-22). Holds the path or command name, never holdout content |
| `rule` | string | Yes | Values: `protected-path`, `holdout-read`, `gh-write`, `not-factory-session`, `runtime-mismatch` |
| `agent_id` | string (agentId) | No | Fixed Agent id (AD-2). Never a display name. Absent for `runtime-mismatch`, a runner-side alert |
| `session_id` | string (sessionId) | No | Claude Code session id. Absent for `runtime-mismatch` |
| `tool` | string | Yes |  |
| `target` | string | Yes | Path, or the first word of the command |

Conditional rules:

- When `rule` is `protected-path` or `holdout-read` or `gh-write` or `not-factory-session`: `agent_id`, `session_id` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Holdout read

```json
{
  "id": "0199a6f0-002f-7000-8000-00000000002f",
  "time": "2026-11-02T09:00:00Z",
  "agent": "runner",
  "kind": "guard.alert",
  "request_id": "runner:alert:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5:0003",
  "rule": "holdout-read",
  "agent_id": "lab-1-dev",
  "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
  "tool": "Bash",
  "target": "cat"
}
```

### Runtime mismatch

```json
{
  "id": "0199a6f0-002f-7000-8000-000000000030",
  "time": "2026-11-02T09:05:00Z",
  "agent": "runner",
  "kind": "guard.alert",
  "request_id": "runner:alert:runtime:0004",
  "rule": "runtime-mismatch",
  "tool": "deploy-runtime",
  "target": ".factory-runtime"
}
```
