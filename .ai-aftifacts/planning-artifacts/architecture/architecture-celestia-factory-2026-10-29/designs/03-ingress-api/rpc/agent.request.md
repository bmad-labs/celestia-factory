# `agent.request`

| Item | Value |
| --- | --- |
| Method | `agent.request` |
| Command | `celestia request` (JSON on stdin; `celestia request --help` prints this contract) |
| Description | Delivery Manager: ask the runner to grade, merge, sync staging, or create or destroy a Lab. A `merge` of a Story PR names `story_id`; a `merge` of a Plan PR names `work_unit`. Operations Director: `merge-proposal` alone, for a Proposal PR or a Blueprint Change PR the Review Lead approved; `gold_approver`, `silver_approver` or `bronze_approver` says for the grade of a Blueprint Change PR whether the runner merges it or the User. PO: `refresh-refs` alone, with `story_ids` and `sha`, after you checked at that `staging` commit that each of those Stories still fits its changed sections; the runner writes their new hashes on `staging` in one commit, with no PR. The runner checks every precondition; the outcome comes to your inbox. |
| Group | runner |
| Called by | `delivery-manager`, `operations-director`, `po` |
| Handled by | `delivery` · `DeliveryController` → `ExecuteRequestUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.request` |
| Schema | [`agent.request.schema.json`](agent.request.schema.json) |
| Requirements | AD-16, AD-19, D14, D32, D34 |

## Request

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `request_id` |  | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `action` |  | string | Yes | Values: `merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`, `merge-proposal`, `refresh-refs` |
| `story_id` |  | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `story_ids` |  | array of string (storyId) | No | refresh-refs: the Stories you checked; only their hashes change |
| `pr` |  | integer (prNumber) | No | GitHub pull request number |
| `sha` |  | string (sha) | No | Full git commit SHA |
| `lab_id` |  | string (labId) | No | Lab slot id, never reused in a project |
| `work_unit` |  | string (workUnit) | No | Work unit id: epic-<N> or spec-<slug> (the Factory's Epic) |
| `names` |  | object | No |  |
|  | `lab` | string | Yes |  |
|  | `dev` | string or object | Yes | The Dev Agent's display name, or `{name, pronouns}` from the Lab naming prompt; a bare name reads `they/them` (FR-37) |
|  | `validator` | string or object | Yes | The App Validator's display name, or `{name, pronouns}` from the Lab naming prompt; a bare name reads `they/them` (FR-37) |
| `changes` |  | array of object | No | merge-proposal: one entry for each change in the PR, in commit order; each is one row of the day's `Blueprint Changed` issue |
|  | `change` | string | Yes | What changed, before and after, in the User's words |
|  | `reason` | string | Yes | Why it changed, in the User's words |

Conditional rules:

- When `action` is `lab-create`: `lab_id`, `work_unit`, `names` required.
- When `action` is `lab-destroy`: `lab_id` required.
- When `action` is `grade`: `story_id`, `pr`, `sha` required.
- When `action` is `merge`: `pr`, `sha` required.
- When `action` is `merge` and `story_id` is absent: `work_unit` required.
- When `action` is `merge-proposal`: `pr`, `sha`, `changes` required.
- When `action` is `refresh-refs`: `story_ids`, `sha` required.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `state` | string | Yes | Values: `accepted`, `done`, `refused` |
| `outcome` | string | No | Set when done |
| `code` | string (errorCode) | No | Factory code (01-project-structure/error-codes.md) |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Not the Delivery Manager, not the Operations Director for `merge-proposal`, or not the PO for `refresh-refs` |
| refused | CF402 | `STALE_BASE` | A named section changed on `staging` after `sha` |
| failed | CF503 | `PUSH_REJECTED` | `staging` took another push twice; run the command again |
| refused | CF610 | `PLAN_INVALID` | The plan on `staging` does not read, or the runner cannot change its hashes alone |
| refused | CF410 | `PAUSED` | Paused |
| refused | CF411 | `UNKNOWN_STORY` | Unknown Story |
| failed | CF601 | `RUNNER_UNAVAILABLE` | The runner does not answer; run the command again in a minute |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |
| failed | CF611 | `COMMAND_NOT_BUILT` | This command is not built yet |

## Examples

### Merge

**Command**

```sh
celestia request <<'JSON'
{"request_id": "delivery-manager:request:merge:42:3f9a1c2b7d4e", "action": "merge", "story_id": "1-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.request", "params": {"request_id": "delivery-manager:request:merge:42:3f9a1c2b7d4e", "action": "merge", "story_id": "1-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Accepted; the outcome comes to your inbox",
  "data": {
    "request_record_id": "0199a6f0-0400-7000-8000-000000000400",
    "state": "accepted"
  }
}
```

### Lab create

**Command**

```sh
celestia request <<'JSON'
{"request_id": "delivery-manager:request:lab-create:epic-2", "action": "lab-create", "lab_id": "lab-2", "work_unit": "epic-2", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.request", "params": {"request_id": "delivery-manager:request:lab-create:epic-2", "action": "lab-create", "lab_id": "lab-2", "work_unit": "epic-2", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Accepted; the outcome comes to your inbox",
  "data": {
    "request_record_id": "0199a6f0-0401-7000-8000-000000000401",
    "state": "accepted"
  }
}
```

### Merge a Proposal

**Command**

```sh
celestia request <<'JSON'
{"request_id": "operations-director:request:merge-proposal:141:3f9a1c2b7d4e", "action": "merge-proposal", "pr": 141, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "changes": [{"change": "A Dev Agent that restarts keeps its own name. Before, it took the name of its Lab.", "reason": "You saw two Agents with the same name."}]}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.request", "params": {"request_id": "operations-director:request:merge-proposal:141:3f9a1c2b7d4e", "action": "merge-proposal", "pr": 141, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "changes": [{"change": "A Dev Agent that restarts keeps its own name. Before, it took the name of its Lab.", "reason": "You saw two Agents with the same name."}]}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Accepted; the outcome comes to your inbox",
  "data": {
    "request_record_id": "0199a6f0-0402-7000-8000-000000000402",
    "state": "accepted"
  }
}
```

### Renew the hashes of two Stories

**Command**

```sh
celestia request <<'JSON'
{"request_id": "po:request:refresh-refs:3f9a1c2b7d4e", "action": "refresh-refs", "story_ids": ["1-1", "1-2"], "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.request", "params": {"request_id": "po:request:refresh-refs:3f9a1c2b7d4e", "action": "refresh-refs", "story_ids": ["1-1", "1-2"], "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Accepted; the outcome comes to your inbox",
  "data": {
    "request_record_id": "0199a6f0-0403-7000-8000-000000000403",
    "state": "accepted"
  }
}
```
