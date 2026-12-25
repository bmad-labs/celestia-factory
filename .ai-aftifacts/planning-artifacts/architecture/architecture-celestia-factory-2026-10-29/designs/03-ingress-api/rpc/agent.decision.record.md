# `agent.decision.record`

| Item | Value |
| --- | --- |
| Method | `agent.decision.record` |
| Command | `celestia decision record` (JSON on stdin; `celestia decision record --help` prints this contract) |
| Description | Record what the User said, word for word, as a Decision Record; a copy is posted where the User can correct it. |
| Group | help |
| Called by | every Role |
| Handled by | `help` · `HelpController` → `RecordDecisionUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.decision.record` |
| Schema | [`agent.decision.record.schema.json`](agent.decision.record.schema.json) |
| Requirements | FR-5, FR-18, AD-14 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `subject` | string | Yes | Values: `split`, `new-epic`, `silver-pr`, `escalation`, `blueprint-reading` |
| `question` | string | Yes |  |
| `user_words` | string | Yes |  |
| `where` | string | Yes | Link, or session id + turn |
| `escalation_id` | string (uuid7) | No | UUIDv7, lower-case hex; sorts by time |
| `pr` | integer (prNumber) | No | GitHub pull request number; required when a `split` or `new-epic` approval covers a Plan PR |
| `sha` | string (sha) | No | Full git commit SHA; required when a `split` or `new-epic` approval covers a Plan PR |
| `work_unit` | string (workUnit) | No | Work unit id: epic-<N> or spec-<slug> (the Factory's Epic) |
| `approves` | boolean | No | True when the User approves; false when the User refuses, wants changes or answers something else. Required for `split`, `new-epic` and `silver-pr` |
| `post_on` | string | No | Issue or PR URL for the copy; default: the Escalation issue or the PR |

Conditional rules:

- When `subject` is `silver-pr`: `pr`, `sha`, `approves` required.
- When `subject` is `split` or `new-epic`: `work_unit`, `approves` required.
- When `subject` is `escalation`: `escalation_id` required.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `decision_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `copy_url` | string (url) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, or the question or `where` mentions the User |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Silver PR

**Command**

```sh
celestia decision record <<'JSON'
{"request_id": "delivery-manager:decision:pr-43", "subject": "silver-pr", "question": "PR 43 touches payments. Merge it?", "user_words": "yes", "where": "https://github.com/tannt/shop/pull/43#pullrequestreview-3001", "pr": 43, "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d", "approves": true}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.decision.record", "params": {"request_id": "delivery-manager:decision:pr-43", "subject": "silver-pr", "question": "PR 43 touches payments. Merge it?", "user_words": "yes", "where": "https://github.com/tannt/shop/pull/43#pullrequestreview-3001", "pr": 43, "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d", "approves": true}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "decision_id": "0199a6f0-0301-7000-8000-000000000301",
    "copy_url": "https://github.com/tannt/shop/pull/43#issuecomment-3002"
  }
}
```
