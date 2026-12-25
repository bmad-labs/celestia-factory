# `agent.issue.open`

| Item | Value |
| --- | --- |
| Method | `agent.issue.open` |
| Command | `celestia issue open` (JSON on stdin; `celestia issue open --help` prints this contract) |
| Description | Open a GitHub issue: a Story issue, a lasting decision, or (DM only) a Release report assigned to the User. |
| Group | github |
| Called by | every Role |
| Handled by | `github_writes` · `GithubWritesController` → `OpenIssueUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.issue.open` |
| Schema | [`agent.issue.open.schema.json`](agent.issue.open.schema.json) |
| Requirements | FR-13, FR-19 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `title` | string | Yes |  |
| `body` | string (text) | Yes |  |
| `labels` | array of string | No |  |
| `assign_user` | boolean | No | Only the DM, Review Lead and Operations Director |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `issue` | integer (issueNumber) | Yes | GitHub issue number |
| `url` | string (url) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, or a text holds a raw record id outside a fenced code block or `<details>`, or a text mentions the User |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Your Role cannot assign the User |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Release report

**Command**

```sh
celestia issue open <<'JSON'
{"request_id": "delivery-manager:release:epic-1", "title": "The login MVP is ready to try", "body": "## What was built\n...\n## How to try it\n...\n## What to check\n...", "labels": ["factory:release"], "assign_user": true}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.issue.open", "params": {"request_id": "delivery-manager:release:epic-1", "title": "The login MVP is ready to try", "body": "## What was built\n...\n## How to try it\n...\n## What to check\n...", "labels": ["factory:release"], "assign_user": true}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "issue": 60,
    "url": "https://github.com/tannt/shop/issues/60"
  }
}
```
