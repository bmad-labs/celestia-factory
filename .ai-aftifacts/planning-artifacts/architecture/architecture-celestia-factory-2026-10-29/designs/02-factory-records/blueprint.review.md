# `blueprint.review` — Blueprint Review

| Item | Value |
| --- | --- |
| Kind | `blueprint.review` |
| File | `.factory/blueprint-reviews/<pr>/<sha>.json` |
| Class | snap, written once |
| Writer | Operations Director (`celestia blueprint review`) |
| Module | `delivery` |
| Schema | [`P_BLUEPRINT_REVIEW`](P_BLUEPRINT_REVIEW.schema.json); record schema [`blueprint.review.schema.json`](blueprint.review.schema.json) |
| Written when | The Operations Director compared one PR SHA that changes a Blueprint file with the User's direction (AD-16, D34). |
| Read by | The runner: the Blueprint grade, the merge, the grade of a Story PR, and the issue `Blueprint Changed`. |
| Requirements | FR-26, AD-16, D34 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_BLUEPRINT_REVIEW** |  |  | The Operations Director's review of one Blueprint change at one PR SHA (AD-16, D34). Snapshot file, written once |
| `pr` | integer (prNumber) | Yes | GitHub pull request number |
| `sha` | string (sha) | Yes | Full git commit SHA |
| `result` | string | Yes | Whether the change fits the User's direction; `conflicts` makes the grade Bronze. Values: `fits`, `conflicts` |
| `conflicts_with` | string | No | The part of the intent or the Decision Record the change conflicts with; absent with `fits` |
| `before` | string | Yes | What the Blueprint said before, in plain words |
| `after` | string | Yes | What it says now, in plain words |
| `why` | string | Yes | Why it changes, in plain words |
| `diagram` | string | Yes | Mermaid source of the change, with no code fence |

Conditional rules:

- When `result` is `conflicts`: `conflicts_with` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| The same input comes again for this PR SHA | Write nothing; post the PR comment when it is missing | — |
| Other input comes for a PR SHA that already has a review | Refuse; the first review stays | `CF104` |
| The PR is not open, its head is another SHA, or it changes no Blueprint file | Refuse | `CF101` |

## Examples

### Fits

```json
{
  "id": "0199a6f0-0027-7000-8000-000000000027",
  "time": "2026-12-30T09:00:00Z",
  "agent": "operations-director",
  "kind": "blueprint.review",
  "request_id": "operations-director:blueprint-review:81:3f9a1c2b7d4e",
  "pr": 81,
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "result": "fits",
  "before": "The design did not say when a locked account opens again.",
  "after": "A locked account opens again after 15 minutes.",
  "why": "The PRD asks for a lock that ends without help.",
  "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"
}
```

### Conflicts

```json
{
  "id": "0199a6f0-0028-7000-8000-000000000028",
  "time": "2026-12-30T10:00:00Z",
  "agent": "operations-director",
  "kind": "blueprint.review",
  "request_id": "operations-director:blueprint-review:83:9d2e3f4a5b6c",
  "pr": 83,
  "sha": "9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e",
  "result": "conflicts",
  "conflicts_with": "Intent, part \"Sign in\": only the User opens a locked account",
  "before": "Only the User opens a locked account.",
  "after": "A locked account opens again after 15 minutes.",
  "why": "The PO saw people who waited a day for help.",
  "diagram": "flowchart LR\n    A[\"5 wrong passwords\"] --> B[\"Locked\"]\n    B --> C[\"Opens after 15 minutes\"]"
}
```
