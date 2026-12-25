# `agent.comment`

| Item | Value |
| --- | --- |
| Method | `agent.comment` |
| Command | `celestia comment` (JSON on stdin; `celestia comment --help` prints this contract) |
| Description | Comment on a PR or issue, answer a review comment, or settle one. One point per comment. |
| Group | github |
| Called by | every Role |
| Handled by | `github_writes` · `GithubWritesController` → `PostCommentUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.comment` |
| Schema | [`agent.comment.schema.json`](agent.comment.schema.json) |
| Requirements | FR-9, FR-10, FR-19 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `target` | string | Yes | Values: `pr`, `issue` |
| `number` | integer | Yes |  |
| `text` | string (text) | Yes |  |
| `in_reply_to` | integer | No | Id of the review comment this text answers. A comment at PR level has no thread, so the runner posts a PR comment that links it |
| `question` | boolean | No | True when the comment asks the User a question. The runner edits the open question comment while the User has not answered, else it posts a new one. Not with `in_reply_to` |
| `resolves` | integer | No | Review Lead only: id of the finding that this reply settles. The runner writes the reply, then resolves the thread, or hides a comment at PR level as resolved. Only with `target` `pr`; not with `in_reply_to` or `question` |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `comment_id` | integer | Yes |  |
| `url` | string (url) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, or a text holds a raw record id outside a fenced code block or `<details>`, or a text mentions the User and is no question; or `resolves` names a comment that is no finding of the Review Lead on this PR |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | `resolves` from another Role than the Review Lead |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Thread reply

**Command**

```sh
celestia comment <<'JSON'
{"request_id": "delivery-manager:comment:42:1001", "target": "pr", "number": 42, "text": "The Story has no audit criterion; can this move to a new Story?", "in_reply_to": 1001}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.comment", "params": {"request_id": "delivery-manager:comment:42:1001", "target": "pr", "number": 42, "text": "The Story has no audit criterion; can this move to a new Story?", "in_reply_to": 1001}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "comment_id": 1003,
    "url": "https://github.com/tannt/shop/pull/42#discussion_r1003"
  }
}
```

### Settle a finding

**Command**

```sh
celestia comment <<'JSON'
{"request_id": "review-lead:settle:42:1001", "target": "pr", "number": 42, "text": "The lock now ends after 15 minutes, as FR-12 says. Finished.", "resolves": 1001}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.comment", "params": {"request_id": "review-lead:settle:42:1001", "target": "pr", "number": 42, "text": "The lock now ends after 15 minutes, as FR-12 says. Finished.", "resolves": 1001}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "comment_id": 1005,
    "url": "https://github.com/tannt/shop/pull/42#discussion_r1005"
  }
}
```
