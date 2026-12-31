# `request.submitted` — Request Submitted

| Item | Value |
| --- | --- |
| Kind | `request.submitted` |
| File | `.factory/requests.jsonl` |
| Class | log |
| Writer | runner, on the request of the DM, the Operations Director or the PO (`celestia request`, `celestia board status`) |
| Module | `delivery` |
| Schema | [`P_REQUEST_SUBMITTED`](P_REQUEST_SUBMITTED.schema.json); record schema [`request.submitted.schema.json`](request.submitted.schema.json) |
| Written when | The DM, the Operations Director for `merge-proposal`, or the PO for `refresh-refs`, asked the runner for a privileged action (AD-16). |
| Read by | The runner; its loop replays a request with no outcome. |
| Requirements | AD-16, D14, D15 |

## Fields

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| **Envelope** |  |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` |  | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` |  | string (date) | Yes | When the writer appended it |
| `agent` |  | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` |  | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` |  | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_REQUEST_SUBMITTED** |  |  |  | The DM, the Operations Director for `merge-proposal`, or the PO for `refresh-refs`, asked the runner for a privileged action (AD-16) |
| `action` |  | string | Yes | Privileged action the DM, the Operations Director for `merge-proposal`, or the PO for `refresh-refs`, asks the runner for (AD-16, D15). Values: `merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`, `board-status`, `merge-proposal`, `refresh-refs` |
| `story_id` |  | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `story_ids` |  | array of string (storyId) | No | refresh-refs: the Stories the PO checked (AD-19) |
| `pr` |  | integer (prNumber) | No | GitHub pull request number |
| `sha` |  | string (sha) | No | Full git commit SHA |
| `lab_id` |  | string (labId) | No | Lab slot id, never reused in a project |
| `names` |  | object | No | lab-create: names generated with the Term Set prompt (D14) |
|  | `lab` | string | Yes |  |
|  | `dev` | string | Yes |  |
|  | `validator` | string | Yes |  |
| `dev_pronouns` |  | string | No | lab-create: the Dev Agent's pronouns, beside the bare name in `names` (FR-37) |
| `validator_pronouns` |  | string | No | lab-create: the App Validator's pronouns, beside the bare name in `names` (FR-37) |
| `work_unit` |  | string (workUnit) | No | lab-create: the unit the Lab serves; plan merge: the unit the Plan PR adds |
| `board_status` |  | string | No | board-status: the board column |
| `changes` |  | array of object | No | merge-proposal, required: one entry for each change in the PR, in the User's words (D32) |
|  | `change` | string | Yes |  |
|  | `reason` | string | Yes |  |
| `change` |  | string | No | merge-proposal, a record written before `changes`: what changed (D32) |
| `reason` |  | string | No | merge-proposal, a record written before `changes`: why it changed (D32) |

Conditional rules:

- When `action` is `refresh-refs`: `story_ids`, `sha` required.
- When `action` is `lab-create`: `lab_id`, `work_unit`, `names` required.
- When `action` is `lab-destroy`: `lab_id` required.
- When `action` is `grade`: `story_id`, `pr`, `sha` required.
- When `action` is `merge`: `pr`, `sha` required.
- When `action` is `board-status`: `story_id`, `board_status` required.
- When `action` is `merge-proposal`: `pr`, `sha` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| `lab-create` without `names` | Refuse | `CF101` |

## Examples

### Merge

```json
{
  "id": "0199a6f0-0400-7000-8000-000000000400",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "request.submitted",
  "request_id": "delivery-manager:request:merge:42:3f9a1c2b7d4e",
  "action": "merge",
  "story_id": "1-2",
  "pr": 42,
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
}
```

### Merge a Proposal

```json
{
  "id": "0199a6f0-0402-7000-8000-000000000402",
  "time": "2026-11-02T09:00:00Z",
  "agent": "operations-director",
  "kind": "request.submitted",
  "request_id": "operations-director:request:merge-proposal:141:3f9a1c2b7d4e",
  "action": "merge-proposal",
  "pr": 141,
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "changes": [
    {
      "change": "A Dev Agent that restarts keeps its own name. Before, it took the name of its Lab.",
      "reason": "You saw two Agents with the same name."
    }
  ]
}
```

### Lab create

```json
{
  "id": "0199a6f0-0027-7000-8000-000000000027",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "request.submitted",
  "request_id": "delivery-manager:request:lab-create:epic-2",
  "action": "lab-create",
  "lab_id": "lab-2",
  "work_unit": "epic-2",
  "names": {
    "lab": "Liyue",
    "dev": "Keqing",
    "validator": "Ganyu"
  }
}
```
