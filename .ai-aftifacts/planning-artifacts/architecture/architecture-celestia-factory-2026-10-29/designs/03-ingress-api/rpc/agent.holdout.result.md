# `agent.holdout.result`

| Item | Value |
| --- | --- |
| Method | `agent.holdout.result` |
| Command | `celestia holdout result` (JSON on stdin; `celestia holdout result --help` prints this contract) |
| Description | App Validator only: record one Holdout Scenario result by id. Never write scenario text anywhere. |
| Group | story |
| Called by | `validator` |
| Handled by | `story` · `StoryController` → `RecordHoldoutResultUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.holdout.result` |
| Schema | [`agent.holdout.result.schema.json`](agent.holdout.result.schema.json) |
| Requirements | FR-8, AD-10 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `target` | string | Yes | Values: `story`, `staging` |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `scenario_id` | string | No |  |
| `criterion` | string | No | The Story acceptance criterion this record proves; exactly one of `scenario_id` and `criterion` is present |
| `sha` | string (sha) | Yes | Full git commit SHA |
| `result` | string | Yes | Values: `pass`, `fail` |

Conditional rules:

- When `target` is `story`: `story_id` required.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Not the App Validator |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |
| failed | CF611 | `COMMAND_NOT_BUILT` | This command is not built yet |

## Examples

### Pass

**Command**

```sh
celestia holdout result <<'JSON'
{"request_id": "lab-1-validator:holdout:1-2:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "1-2", "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.holdout.result", "params": {"request_id": "lab-1-validator:holdout:1-2:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "1-2", "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0029-7000-8000-000000000029"
  }
}
```
