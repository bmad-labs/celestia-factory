# `agent.final-save`

| Item | Value |
| --- | --- |
| Method | `agent.final-save` |
| Command | `celestia final-save` (JSON on stdin; `celestia final-save --help` prints this contract) |
| Description | Tell the runner your final save is written (Diary, Memory, Wiki). Call it last, after a shutdown notice. |
| Group | memory |
| Called by | every Role |
| Handled by | `sessions` · `SessionsController` → `ConfirmFinalSaveUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.final-save` |
| Schema | [`agent.final-save.schema.json`](agent.final-save.schema.json) |
| Requirements | FR-36, AD-1 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `acknowledged` | boolean | Yes | Values: `true` |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| failed | CF601 | `RUNNER_UNAVAILABLE` | The runner does not answer; it times the save out itself |

## Examples

### Done

**Command**

```sh
celestia final-save <<'JSON'
{"request_id": "lab-1-dev:final-save:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.final-save", "params": {"request_id": "lab-1-dev:final-save:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "acknowledged": true
  }
}
```
