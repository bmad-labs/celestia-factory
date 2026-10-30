# `agent.escalation.open`

| Item | Value |
| --- | --- |
| Method | `agent.escalation.open` |
| Command | `celestia escalation open` (JSON on stdin; `celestia escalation open --help` prints this contract) |
| Description | Ask the User one question as a GitHub issue assigned to them, with options, your pick and a default; or close one you opened. |
| Group | help |
| Called by | `delivery-manager`, `review-lead`, `operations-director` |
| Handled by | `help` · `HelpController` → `OpenEscalationUseCase, CloseEscalationUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.escalation.open` |
| Schema | [`agent.escalation.open.schema.json`](agent.escalation.open.schema.json) |
| Requirements | FR-16, FR-17, FR-20 |

## Request

Variant 1:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `escalation_kind` | string | Yes | Why the User is asked. Values: `decision`, `rescue`, `silver-review` |
| `question` | string | Yes |  |
| `context` | string (text) | Yes | Short; quote the code inline (FR-20) |
| `options` | array of string | Yes |  |
| `recommendation` | string | Yes |  |
| `default` | string | Yes |  |
| `default_safe` | boolean | Yes |  |
| `deadline_hours` | integer | No | Default 24 |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `pr` | integer (prNumber) | No | GitHub pull request number |
| `sha` | string (sha) | No | Full git commit SHA |
| `help_id` | string (uuid7) | No | UUIDv7, lower-case hex; sorts by time |

- When `escalation_kind` is `silver-review`: `pr`, `sha` required.

Variant 2:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `close` | string (uuid7) | Yes | The Escalation to close |
| `outcome` | string (text) | Yes |  |



## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `escalation_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `issue` | integer (issueNumber) | Yes | GitHub issue number |
| `url` | string (url) | Yes |  |
| `deadline` | string (date) | No | ISO-8601 UTC |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Your Role cannot ask the User |
| refused | CF303 | `NOT_OWNER` | close: you did not open it |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Rescue

**Command**

```sh
celestia escalation open <<'JSON'
{"request_id": "delivery-manager:escalation:1-2:rescue", "escalation_kind": "rescue", "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?", "context": "PR 42 failed review 5 times:\n```py\nif attempts >= 5: lock_until = now + timedelta(minutes=15)\n```", "options": ["Unlock after 15 minutes", "Admin unlocks only"], "recommendation": "Unlock after 15 minutes", "default": "Story 1-2 waits; other Stories go on", "default_safe": false, "story_id": "1-2", "pr": 42}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.escalation.open", "params": {"request_id": "delivery-manager:escalation:1-2:rescue", "escalation_kind": "rescue", "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?", "context": "PR 42 failed review 5 times:\n```py\nif attempts >= 5: lock_until = now + timedelta(minutes=15)\n```", "options": ["Unlock after 15 minutes", "Admin unlocks only"], "recommendation": "Unlock after 15 minutes", "default": "Story 1-2 waits; other Stories go on", "default_safe": false, "story_id": "1-2", "pr": 42}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
    "issue": 57,
    "url": "https://github.com/tannt/shop/issues/57",
    "deadline": "2026-11-03T09:00:00Z"
  }
}
```

### Lab Agent tries

**Command**

```sh
celestia escalation open <<'JSON'
{"request_id": "lab-1-dev:escalation:x", "escalation_kind": "decision", "question": "?", "context": "x", "options": ["a", "b"], "recommendation": "a", "default": "a", "default_safe": true}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.escalation.open", "params": {"request_id": "lab-1-dev:escalation:x", "escalation_kind": "decision", "question": "?", "context": "x", "options": ["a", "b"], "recommendation": "a", "default": "a", "default_safe": true}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF201",
  "message": "Your Role cannot use this command"
}
```
