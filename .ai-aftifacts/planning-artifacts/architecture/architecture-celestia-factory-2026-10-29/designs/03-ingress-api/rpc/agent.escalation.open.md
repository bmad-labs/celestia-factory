# `agent.escalation.open`

| Item | Value |
| --- | --- |
| Method | `agent.escalation.open` |
| Command | `celestia escalation open` (JSON on stdin; `celestia escalation open --help` prints this contract) |
| Description | Ask the User one question, assigned to them, in plain words: a comment on the PR when it names `pr`, else a GitHub issue; with the steps, the replies, what each reply does, your pick and a default; or close one you opened. |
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
| `work` | string (text) | Yes | What the Factory was doing, from zero, in plain words. It stands below the question |
| `question` | string | Yes | One plain question; on an issue it is also the title |
| `context` | string (text) | Yes | The problem in words that need no source code; quoted code goes in `details` (FR-20) |
| `steps` | array of string | Yes | Short plain step labels in order. The runner draws the picture from them; send no Mermaid text |
| `current_step` | integer | Yes | The number in `steps`, from 1, where the work is now |
| `options` | array of string | Yes | The replies; the User may answer with the number of one |
| `option_effects` | array of string | Yes | What happens after each reply, one per option, in the order of `options` |
| `recommended_option` | integer | Yes | The number in `options`, from 1, that you recommend |
| `recommendation` | string | Yes | The reason for the reply you recommend |
| `default` | string | Yes | What the Factory does when the deadline passes |
| `default_safe` | boolean | Yes |  |
| `deadline_hours` | integer | No | Default 24 |
| `details` | string (text) | No | Ids, SHAs and raw facts for the collapsed `Technical details` block; the only field that may hold them |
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
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, a list has the wrong length, or a text holds a raw record id outside a fenced code block or `<details>` |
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
{"request_id": "delivery-manager:escalation:1-2:rescue", "escalation_kind": "rescue", "work": "The Factory is building the login page of your shop. One part of it locks an account after 5 wrong passwords.", "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?", "context": "The plan does not say how a locked account opens again. The builder made a timer, and the reviewer refused it 5 times:\n```py\nif attempts >= 5: lock_until = now + timedelta(minutes=15)\n```", "steps": ["Write the code", "Test it", "Review it", "Merge it"], "current_step": 3, "options": ["Unlock after 15 minutes", "Admin unlocks only"], "option_effects": ["The timer stays as it is, and the review goes on.", "The builder removes the timer and adds an unlock button for admins."], "recommended_option": 1, "recommendation": "Your customers can log in again without help, and 15 minutes still stops a password robot.", "default": "The login page waits. The Factory goes on with other work.", "default_safe": false, "story_id": "1-2", "pr": 42}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.escalation.open", "params": {"request_id": "delivery-manager:escalation:1-2:rescue", "escalation_kind": "rescue", "work": "The Factory is building the login page of your shop. One part of it locks an account after 5 wrong passwords.", "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?", "context": "The plan does not say how a locked account opens again. The builder made a timer, and the reviewer refused it 5 times:\n```py\nif attempts >= 5: lock_until = now + timedelta(minutes=15)\n```", "steps": ["Write the code", "Test it", "Review it", "Merge it"], "current_step": 3, "options": ["Unlock after 15 minutes", "Admin unlocks only"], "option_effects": ["The timer stays as it is, and the review goes on.", "The builder removes the timer and adds an unlock button for admins."], "recommended_option": 1, "recommendation": "Your customers can log in again without help, and 15 minutes still stops a password robot.", "default": "The login page waits. The Factory goes on with other work.", "default_safe": false, "story_id": "1-2", "pr": 42}}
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
{"request_id": "lab-1-dev:escalation:x", "escalation_kind": "decision", "work": "x", "question": "?", "context": "x", "steps": ["a", "b"], "current_step": 1, "options": ["a", "b"], "option_effects": ["a", "b"], "recommended_option": 1, "recommendation": "a", "default": "a", "default_safe": true}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.escalation.open", "params": {"request_id": "lab-1-dev:escalation:x", "escalation_kind": "decision", "work": "x", "question": "?", "context": "x", "steps": ["a", "b"], "current_step": 1, "options": ["a", "b"], "option_effects": ["a", "b"], "recommended_option": 1, "recommendation": "a", "default": "a", "default_safe": true}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF201",
  "message": "Your Role cannot use this command"
}
```
