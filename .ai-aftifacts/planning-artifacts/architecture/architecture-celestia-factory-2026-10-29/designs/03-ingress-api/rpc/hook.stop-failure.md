# `hook.stop-failure`

| Item | Value |
| --- | --- |
| Method | `hook.stop-failure` |
| Description | A turn failed. On rate_limit the runner pauses all Agents until resets_at; it is never a crash. |
| Group | hook |
| Called by | `hook` |
| Handled by | `metering` · `MeteringController` → `HandleRateLimitUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `hook.stop-failure` |
| Schema | [`hook.stop-failure.schema.json`](hook.stop-failure.schema.json) |
| Requirements | AD-13 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `session_id` | string (sessionId) | Yes | Claude Code session id from the hook input |
| `error` | string | Yes | StopFailure matcher value, e.g. rate_limit |
| `resets_at` | string (date) | No | ISO-8601 UTC |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

`data` is an empty object.

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |

## Examples

### Rate limit

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.stop-failure", "params": {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "error": "rate_limit", "resets_at": "2026-11-02T14:00:00Z"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {}
}
```
