# `agent.push`

| Item | Value |
| --- | --- |
| Method | `agent.push` |
| Command | `celestia push` (JSON on stdin; `celestia push --help` prints this contract) |
| Description | Push your own worktree branch to GitHub with the Factory identity, and write one branch.pushed record. |
| Group | github |
| Called by | every Role |
| Handled by | `github_writes` · `GithubWritesController` → `PushOwnBranchUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.push` |
| Schema | [`agent.push.schema.json`](agent.push.schema.json) |
| Requirements | AD-8, AD-14 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `branch` | string | Yes | Your own branch |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `branch` | string | Yes |  |
| `sha` | string (sha) | Yes | Full git commit SHA |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF206 | `BRANCH_NOT_OWN` | Not your branch |
| failed | CF503 | `PUSH_REJECTED` | Push rejected |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Push

**Command**

```sh
celestia push <<'JSON'
{"request_id": "lab-1-dev:push:1-2:3f9a1c2b", "branch": "story/1-2-login-lockout"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.push", "params": {"request_id": "lab-1-dev:push:1-2:3f9a1c2b", "branch": "story/1-2-login-lockout"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "branch": "story/1-2-login-lockout",
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
  }
}
```
