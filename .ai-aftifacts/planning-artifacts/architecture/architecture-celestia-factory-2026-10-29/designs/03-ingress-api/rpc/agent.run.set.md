# `agent.run.set`

| Item | Value |
| --- | --- |
| Method | `agent.run.set` |
| Command | `celestia run set` (JSON on stdin; `celestia run set --help` prints this contract) |
| Description | Move a Story to the run state you own (canon Status transitions). |
| Group | story |
| Called by | `delivery-manager`, `dev`, `validator`, `review-lead` |
| Handled by | `story` · `StoryController` → `SetRunStateUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.run.set` |
| Schema | [`agent.run.set.schema.json`](agent.run.set.schema.json) |
| Requirements | FR-7, AD-11 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `story_id` | string (storyId) | Yes | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `to` | string | Yes | Story run state; moves only as the canon table says. Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `lab_id` | string (labId) | No | Required for claimed |
| `pr` | integer (prNumber) | No | GitHub pull request number |
| `sha` | string (sha) | No | The SHA the new state is about: on `claimed`, the `origin/staging` commit a `feature` or `fix` Story starts from, or the `origin/<main_branch>` commit a `kind: setup` Story starts from (AD-23, the `main_branch` setting); from `validating` on, the validated, reviewed or graded SHA |
| `reason` | string | No |  |

Conditional rules:

- When `to` is `claimed`: `lab_id` required.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `from` | string or null | Yes | Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `to` | string | Yes | Story run state; moves only as the canon table says. Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `packet` | object or null | No | The review packet the runner built when `to` is `reviewing`: Blueprint refs, the Story, the diff, CI results and holdout results; never holdout text (AD-21). Absent on every other move |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF411 | `UNKNOWN_STORY` | Unknown Story |
| refused | CF302 | `STATE_MOVE_INVALID` | Move not allowed from the current state |
| refused | CF303 | `NOT_OWNER` | Your Role does not own this state |
| refused | CF304 | `REVIEW_NOT_READY` | to reviewing: CI or the App Validator has not passed at this SHA |
| refused | CF410 | `PAUSED` | Paused |
| refused | CF408 | `BUDGET_LIMIT` | Budget at 90 % |
| refused | CF409 | `PLAN_LIMIT` | Plan limit at 90 % |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |
| failed | CF611 | `COMMAND_NOT_BUILT` | This command is not built yet |
| refused | CF413 | `STORY_NOT_READY` | Not ready to start: the message names the failed check |

## Examples

### Claim

**Command**

```sh
celestia run set <<'JSON'
{"request_id": "delivery-manager:run:1-2:claimed:1", "story_id": "1-2", "to": "claimed", "lab_id": "lab-1", "reason": "Next ready Story"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.run.set", "params": {"request_id": "delivery-manager:run:1-2:claimed:1", "story_id": "1-2", "to": "claimed", "lab_id": "lab-1", "reason": "Next ready Story"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-001f-7000-8000-00000000001f",
    "from": null,
    "to": "claimed"
  }
}
```

### Over budget

**Command**

```sh
celestia run set <<'JSON'
{"request_id": "delivery-manager:run:1-3:claimed:1", "story_id": "1-3", "to": "claimed", "lab_id": "lab-1"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.run.set", "params": {"request_id": "delivery-manager:run:1-3:claimed:1", "story_id": "1-3", "to": "claimed", "lab_id": "lab-1"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF408",
  "message": "The daily budget is at 90 % or more; no new Story starts today"
}
```
