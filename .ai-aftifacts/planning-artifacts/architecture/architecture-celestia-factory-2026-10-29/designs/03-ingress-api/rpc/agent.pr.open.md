# `agent.pr.open`

| Item | Value |
| --- | --- |
| Method | `agent.pr.open` |
| Command | `celestia pr open` (JSON on stdin; `celestia pr open --help` prints this contract) |
| Description | Open a pull request of your PR kind. The body starts with a plain summary; detail below. |
| Group | github |
| Called by | every Role |
| Handled by | `github_writes` · `GithubWritesController` → `OpenPrUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.pr.open` |
| Schema | [`agent.pr.open.schema.json`](agent.pr.open.schema.json) |
| Requirements | FR-8, FR-20, AD-23 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `kind` | string | Yes | Values: `story`, `plan`, `retro`, `blueprint`, `proposal`, `setup` |
| `branch` | string | Yes |  |
| `title` | string | Yes |  |
| `summary` | string | Yes | Plain words, read in 30 seconds |
| `body` | string (text) | Yes | What was built, what was decided and why |
| `story_id` | string (storyId) | No | Factory Story id. Required for `story` and `setup`; the runner writes a Setup Story's `done` on the `main` → `staging` sync |
| `draft` | boolean | No | Open the PR as a draft (RD-6): the PO's Plan PR with the split question, assigned to the User |
| `assignee` | string | No | GitHub login to assign the PR to (RD-6): the User's `user_github_login` for a Plan PR's split question; the runner leaves it out on any PR that is not a draft Plan PR |
| `explanation` | object (changeExplanation) | No | What the PR changes, in plain words with no file name and no code. Required for `story` and `setup`, and refused `CF101` for another kind. The runner draws the picture and the table from it, above your `body`. The PR does not show `headline`, so say it in `summary` too |

Conditional rules:

- When `kind` is `story` or `setup`: `story_id`, `explanation` required.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `pr` | integer (prNumber) | Yes | GitHub pull request number |
| `url` | string (url) | Yes |  |
| `base` | string | Yes | Values: `staging`, `main` |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, `explanation` is missing for `story` or `setup` or given for another kind, or a text holds a raw record id outside a fenced code block or `<details>`, or a text mentions the User; a second open Plan PR of a work unit, or a second open Blueprint Change PR of your Role and grade; or a `plan/`, `blueprint/` or `proposal/` branch whose PR already merged (D34) |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Your Role cannot open this PR kind (AD-23) |
| refused | CF206 | `BRANCH_NOT_OWN` | Not your branch |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Story PR

**Command**

```sh
celestia pr open <<'JSON'
{"request_id": "lab-1-dev:pr:1-2", "kind": "story", "branch": "story/1-2-login-lockout", "title": "1-2: lock the account after 5 failed logins", "summary": "Login now locks after 5 failed tries and shows when it unlocks.", "body": "## Built\n...\n## Decided\n...", "story_id": "1-2", "explanation": {"headline": "A person who types a wrong password five times waits 15 minutes.", "before": ["5 wrong passwords", "The person tries again at once"], "after": ["5 wrong passwords", "NEW: the account is locked for 15 minutes"], "changes": [{"what": "The account locks after 5 wrong passwords", "why": "Nobody can guess a password with many tries"}]}}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.pr.open", "params": {"request_id": "lab-1-dev:pr:1-2", "kind": "story", "branch": "story/1-2-login-lockout", "title": "1-2: lock the account after 5 failed logins", "summary": "Login now locks after 5 failed tries and shows when it unlocks.", "body": "## Built\n...\n## Decided\n...", "story_id": "1-2", "explanation": {"headline": "A person who types a wrong password five times waits 15 minutes.", "before": ["5 wrong passwords", "The person tries again at once"], "after": ["5 wrong passwords", "NEW: the account is locked for 15 minutes"], "changes": [{"what": "The account locks after 5 wrong passwords", "why": "Nobody can guess a password with many tries"}]}}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "pr": 42,
    "url": "https://github.com/tannt/shop/pull/42",
    "base": "staging"
  }
}
```
