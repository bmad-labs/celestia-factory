# `agent.blueprint.review`

| Item | Value |
| --- | --- |
| Method | `agent.blueprint.review` |
| Command | `celestia blueprint review` (JSON on stdin; `celestia blueprint review --help` prints this contract) |
| Description | Operations Director only: say whether a PR that changes a Blueprint file fits the User's direction, and show the change as a picture. Records one review per PR and head SHA, and shows it in one PR comment. A new head needs a new review, which edits that comment. `conflicts` makes the grade Bronze. |
| Group | runner |
| Called by | `operations-director` |
| Handled by | `delivery` · `DeliveryController` → `ReviewBlueprintUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.blueprint.review` |
| Schema | [`agent.blueprint.review.schema.json`](agent.blueprint.review.schema.json) |
| Requirements | FR-26, AD-16, D34 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `pr` | integer (prNumber) | Yes | GitHub pull request number |
| `sha` | string (sha) | Yes | The head SHA of the PR |
| `result` | string | Yes | Whether the change fits the intent and the Decision Records. Values: `fits`, `conflicts` |
| `conflicts_with` | string | No | The part of the intent or the Decision Record it conflicts with, in words. Required with `conflicts`, refused with `fits` |
| `before` | string | Yes | What the Blueprint said before, in plain words for the User |
| `after` | string | Yes | What it says now, in plain words for the User |
| `why` | string | Yes | Why it changes, in plain words for the User |
| `diagram` | string | Yes | Mermaid source of the change, with no code fence. The first line names the kind: `flowchart`, `graph`, `sequenceDiagram`, `stateDiagram-v2`, `stateDiagram`, `classDiagram` or `erDiagram` |

Conditional rules:

- When `result` is `conflicts`: `conflicts_with` required.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `pr` | integer (prNumber) | Yes | GitHub pull request number |
| `sha` | string (sha) | Yes | Full git commit SHA |
| `grade` | string | No | The grade of a Blueprint Change PR. Absent for a Story PR: the Delivery Manager asks for that grade. Values: `gold`, `silver`, `bronze` |
| `url` | string (url) | Yes | The PR comment |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema; the PR is not open, is at another head or changes no Blueprint file; the diagram holds a code fence or an unknown kind; or a text mentions the User |
| invalid | CF104 | `REQUEST_ID_REUSED` | This PR and SHA already have a review with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Not the Operations Director |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused |

## Examples

### Fits

**Command**

```sh
celestia blueprint review <<'JSON'
{"request_id": "operations-director:blueprint-review:81:3f9a1c2b7d4e", "pr": 81, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fits", "before": "The design did not say when a locked account opens again.", "after": "A locked account opens again after 15 minutes.", "why": "The PRD asks for a lock that ends without help.", "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.blueprint.review", "params": {"request_id": "operations-director:blueprint-review:81:3f9a1c2b7d4e", "pr": 81, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fits", "before": "The design did not say when a locked account opens again.", "after": "A locked account opens again after 15 minutes.", "why": "The PRD asks for a lock that ends without help.", "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "pr": 81,
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "grade": "gold",
    "url": "https://github.com/tannt/shop/pull/81#issuecomment-3001"
  }
}
```

### Conflicts

**Command**

```sh
celestia blueprint review <<'JSON'
{"request_id": "operations-director:blueprint-review:83:9d2e3f4a5b6c", "pr": 83, "sha": "9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e", "result": "conflicts", "conflicts_with": "Intent, part \"Sign in\": only the User opens a locked account", "before": "Only the User opens a locked account.", "after": "A locked account opens again after 15 minutes.", "why": "The PO saw people who waited a day for help.", "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.blueprint.review", "params": {"request_id": "operations-director:blueprint-review:83:9d2e3f4a5b6c", "pr": 83, "sha": "9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e", "result": "conflicts", "conflicts_with": "Intent, part \"Sign in\": only the User opens a locked account", "before": "Only the User opens a locked account.", "after": "A locked account opens again after 15 minutes.", "why": "The PO saw people who waited a day for help.", "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "pr": 83,
    "sha": "9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e",
    "grade": "bronze",
    "url": "https://github.com/tannt/shop/pull/83#issuecomment-3002"
  }
}
```

### The head moved

**Command**

```sh
celestia blueprint review <<'JSON'
{"request_id": "operations-director:blueprint-review:81:3f9a1c2b7d4e", "pr": 81, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fits", "before": "The design did not say when a locked account opens again.", "after": "A locked account opens again after 15 minutes.", "why": "The PRD asks for a lock that ends without help.", "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.blueprint.review", "params": {"request_id": "operations-director:blueprint-review:81:3f9a1c2b7d4e", "pr": 81, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fits", "before": "The design did not say when a locked account opens again.", "after": "A locked account opens again after 15 minutes.", "why": "The PRD asks for a lock that ends without help.", "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "invalid",
  "code": "CF101",
  "message": "sha: PR 81 is at 9d2e3f4a5b6c, not at 3f9a1c2b7d4e; review the head"
}
```
