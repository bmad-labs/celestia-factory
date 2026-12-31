# `agent.review.verdict`

| Item | Value |
| --- | --- |
| Method | `agent.review.verdict` |
| Command | `celestia review verdict` (JSON on stdin; `celestia review verdict --help` prints this contract) |
| Description | Review Lead only: approve or send back one PR SHA, a Story PR, a `plan/*` PR or a `retro/*` PR. Posts one GitHub review, one inline comment per finding, and records the verdict. |
| Group | story |
| Called by | `review-lead` |
| Handled by | `story` · `StoryController` → `SubmitVerdictUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.review.verdict` |
| Schema | [`agent.review.verdict.schema.json`](agent.review.verdict.schema.json) |
| Requirements | FR-9, FR-10, AD-21, D5 |

## Request

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `request_id` |  | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `story_id` |  | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6). Absent for a `plan/*` or `retro/*` PR, which is keyed by `pr` and `sha`; a Story id with either head answers `CF101` |
| `pr` |  | integer (prNumber) | Yes | GitHub pull request number |
| `sha` |  | string (sha) | Yes | Full git commit SHA |
| `verdict` |  | string | Yes | Review Lead verdict. Values: `approve`, `send-back` |
| `summary` |  | string | Yes | The exact line: `Approve.`, `Send back: <n> findings.`, or `Send back: earlier comments are still open.` |
| `findings` |  | array of object | Yes | The new findings. A `send-back` names at least one, or an earlier one is still open |
|  | `path` | string | No |  |
|  | `line` | integer | No |  |
|  | `severity` | string | Yes | Values: `blocking`, `should-fix`, `suggestion` |
|  | `breaking` | boolean | No | true: the change breaks code or stored data that exists (FR-33). Such a finding raises a risk flag, also after it is settled; absent means false |
|  | `cites` | string | Yes | Blueprint section, Story criterion or failed scenario id |
|  | `text` | string (text) | Yes |  |
| `explanation` |  | object (changeExplanation) | No | For an `approve` with a `story_id`, and required there: what the PR changes, in plain words with no file name and no code. The User reads it when the PR waits for an approval |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `verdict_path` | string | Yes |  |
| `review_url` | string (url) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, a text mentions the User, or an `approve` with a `story_id` has no `explanation` |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Not the Review Lead |
| refused | CF304 | `REVIEW_NOT_READY` | CI or the App Validator has not passed at this SHA |
| refused | CF414 | `VERDICT_SHA_NOT_HEAD` | This SHA is not the PR head; review the head, or ask the DM to re-grade |
| refused | CF415 | `REVIEW_COMMENT_OPEN` | `approve` while a review comment of this PR is open |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |
| failed | CF611 | `COMMAND_NOT_BUILT` | This command is not built yet |

## Examples

### Send back

**Command**

```sh
celestia review verdict <<'JSON'
{"request_id": "review-lead:verdict:42:3f9a1c2b7d4e", "story_id": "1-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends; FR-12 AC2 says the User decides the unlock rule."}]}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.review.verdict", "params": {"request_id": "review-lead:verdict:42:3f9a1c2b7d4e", "story_id": "1-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends; FR-12 AC2 says the User decides the unlock rule."}]}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "verdict_path": "reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json",
    "review_url": "https://github.com/tannt/shop/pull/42#pullrequestreview-1000"
  }
}
```

### Approve

**Command**

```sh
celestia review verdict <<'JSON'
{"request_id": "review-lead:verdict:42:9d2e", "story_id": "1-2", "pr": 42, "sha": "9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e", "verdict": "approve", "summary": "Approve.", "findings": [], "explanation": {"headline": "A person who types a wrong password five times can sign in again after 15 minutes.", "before": ["5 wrong passwords", "The account is locked", "It stays locked"], "after": ["5 wrong passwords", "The account is locked", "It opens after 15 minutes"], "changes": [{"what": "The lock ends after 15 minutes", "why": "The product rule asks for it, and the old lock never ended"}, {"what": "The count of wrong passwords starts again after a good sign-in", "why": "Old mistakes must not lock a person who signed in correctly"}], "watch_out": "Tested with a simulated clock only."}}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.review.verdict", "params": {"request_id": "review-lead:verdict:42:9d2e", "story_id": "1-2", "pr": 42, "sha": "9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e", "verdict": "approve", "summary": "Approve.", "findings": [], "explanation": {"headline": "A person who types a wrong password five times can sign in again after 15 minutes.", "before": ["5 wrong passwords", "The account is locked", "It stays locked"], "after": ["5 wrong passwords", "The account is locked", "It opens after 15 minutes"], "changes": [{"what": "The lock ends after 15 minutes", "why": "The product rule asks for it, and the old lock never ended"}, {"what": "The count of wrong passwords starts again after a good sign-in", "why": "Old mistakes must not lock a person who signed in correctly"}], "watch_out": "Tested with a simulated clock only."}}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "verdict_path": "reviews/42/9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e.json",
    "review_url": "https://github.com/tannt/shop/pull/42#pullrequestreview-1002"
  }
}
```

### Too early

**Command**

```sh
celestia review verdict <<'JSON'
{"request_id": "review-lead:verdict:42:8c1d", "story_id": "1-2", "pr": 42, "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d", "verdict": "approve", "summary": "Approve.", "findings": [], "explanation": {"headline": "A person who types a wrong password five times can sign in again after 15 minutes.", "before": ["5 wrong passwords", "The account is locked", "It stays locked"], "after": ["5 wrong passwords", "The account is locked", "It opens after 15 minutes"], "changes": [{"what": "The lock ends after 15 minutes", "why": "The product rule asks for it, and the old lock never ended"}, {"what": "The count of wrong passwords starts again after a good sign-in", "why": "Old mistakes must not lock a person who signed in correctly"}], "watch_out": "Tested with a simulated clock only."}}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.review.verdict", "params": {"request_id": "review-lead:verdict:42:8c1d", "story_id": "1-2", "pr": 42, "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d", "verdict": "approve", "summary": "Approve.", "findings": [], "explanation": {"headline": "A person who types a wrong password five times can sign in again after 15 minutes.", "before": ["5 wrong passwords", "The account is locked", "It stays locked"], "after": ["5 wrong passwords", "The account is locked", "It opens after 15 minutes"], "changes": [{"what": "The lock ends after 15 minutes", "why": "The product rule asks for it, and the old lock never ended"}, {"what": "The count of wrong passwords starts again after a good sign-in", "why": "Old mistakes must not lock a person who signed in correctly"}], "watch_out": "Tested with a simulated clock only."}}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF304",
  "message": "CI and the App Validator have not passed at this SHA"
}
```

### Plan PR

**Command**

```sh
celestia review verdict <<'JSON'
{"request_id": "review-lead:verdict:58:7b2c", "pr": 58, "sha": "7b2c3d4e5f6a708192a3b4c5d6e7f8091a2b3c4d", "verdict": "approve", "summary": "Approve.", "findings": []}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.review.verdict", "params": {"request_id": "review-lead:verdict:58:7b2c", "pr": 58, "sha": "7b2c3d4e5f6a708192a3b4c5d6e7f8091a2b3c4d", "verdict": "approve", "summary": "Approve.", "findings": []}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "verdict_path": "reviews/58/7b2c3d4e5f6a708192a3b4c5d6e7f8091a2b3c4d.json",
    "review_url": "https://github.com/tannt/shop/pull/58#pullrequestreview-1004"
  }
}
```
