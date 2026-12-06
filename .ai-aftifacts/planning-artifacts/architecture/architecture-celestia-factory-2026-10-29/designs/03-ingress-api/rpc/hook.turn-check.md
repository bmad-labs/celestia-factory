# `hook.turn-check`

| Item | Value |
| --- | --- |
| Method | `hook.turn-check` |
| Description | An Agent turn is ending; the runner checks the turn-end contract and answers block with a reason, or nothing. |
| Group | hook |
| Called by | `hook` |
| Handled by | `sessions` · `SessionsController` → `CheckTurnOutcomeUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `hook.turn-check` |
| Schema | [`hook.turn-check.schema.json`](hook.turn-check.schema.json) |
| Requirements | AD-26, FR-34, FR-17 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `session_id` | string (sessionId) | Yes | Claude Code session id from the hook input |
| `stop_hook_active` | boolean | Yes | True when Claude is already continuing because of a stop hook |
| `last_assistant_message` | string | No | The turn's last assistant text, cut at 20000 characters |
| `background_tasks` | integer | Yes | Count of the hook input's background_tasks entries |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `decision` | string | No | Present only when the turn must go on. Values: `block` |
| `reason` | string | No | What is missing: the open obligations, the Role's outcome commands and `celestia turn done`, or the rule that the User is asked only through an Escalation |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| refused | CF207 | `SESSION_NOT_FACTORY` | Unknown session |

## Examples

### Turn has an outcome

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.turn-check", "params": {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "stop_hook_active": false, "last_assistant_message": "I asked Neuvillette to review PR #81 at 3f5ea07.", "background_tasks": 0}}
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

### Turn with no outcome

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "hook.turn-check", "params": {"session_id": "7a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d", "stop_hook_active": false, "last_assistant_message": "Keqing validated todo-cli.1, so I am waiting for the review.", "background_tasks": 0}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "decision": "block",
    "reason": "This turn recorded no outcome. Open: item 0199a6f0-0042 (todo-cli.1 passed validation at d049ace). Decide the next step: a SendMessage to the Agent who should act, celestia run set, celestia help-request open, celestia escalation open, or celestia turn done --reason if nothing comes next."
  }
}
```
