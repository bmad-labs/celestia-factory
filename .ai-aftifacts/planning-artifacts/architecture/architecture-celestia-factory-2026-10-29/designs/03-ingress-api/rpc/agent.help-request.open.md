# `agent.help-request.open`

| Item | Value |
| --- | --- |
| Method | `agent.help-request.open` |
| Command | `celestia help-request open` (JSON on stdin; `celestia help-request open --help` prints this contract) |
| Description | Ask for help at your first ladder step. Say what is blocked, what you tried, where you looked, options and your pick. |
| Group | help |
| Called by | every Role |
| Handled by | `help` · `HelpController` → `OpenHelpUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.help-request.open` |
| Schema | [`agent.help-request.open.schema.json`](agent.help-request.open.schema.json) |
| Requirements | FR-15, FR-34 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `blocked` | string (text) | Yes |  |
| `tried` | string (text) | Yes |  |
| `looked` | array of string | Yes | Where you looked and what you found |
| `options` | array of string | Yes |  |
| `recommendation` | string (text) | Yes |  |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `help_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `step` | string | Yes | Help ladder step. Values: `lab`, `delivery-manager`, `higher` |
| `helpers` | array of string (agentId) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Lab step

**Command**

```sh
celestia help-request open <<'JSON'
{"request_id": "lab-1-dev:help:0001", "story_id": "1-2", "blocked": "The e2e test for the lock message cannot log in.", "tried": "Seed users from fixtures/users.json; all get 401.", "looked": ["architecture §5 test data: no seed user named"], "options": ["Create a seed user", "Use the validator's seed user"], "recommendation": "Use the validator's seed user."}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.help-request.open", "params": {"request_id": "lab-1-dev:help:0001", "story_id": "1-2", "blocked": "The e2e test for the lock message cannot log in.", "tried": "Seed users from fixtures/users.json; all get 401.", "looked": ["architecture §5 test data: no seed user named"], "options": ["Create a seed user", "Use the validator's seed user"], "recommendation": "Use the validator's seed user."}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "help_id": "0199a6f0-0100-7000-8000-000000000100",
    "step": "lab",
    "helpers": [
      "lab-1-validator"
    ]
  }
}
```

### Nothing looked up

**Command**

```sh
celestia help-request open <<'JSON'
{"request_id": "lab-1-dev:help:0002", "blocked": "x", "tried": "y", "looked": [], "options": ["a"], "recommendation": "a"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.help-request.open", "params": {"request_id": "lab-1-dev:help:0002", "blocked": "x", "tried": "y", "looked": [], "options": ["a"], "recommendation": "a"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "invalid",
  "code": "CF101",
  "message": "looked needs at least one place: look before asking (FR-15)"
}
```
