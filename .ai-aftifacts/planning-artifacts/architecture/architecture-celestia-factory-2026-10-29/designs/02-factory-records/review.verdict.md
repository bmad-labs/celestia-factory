# `review.verdict` — Review Verdict

| Item | Value |
| --- | --- |
| Kind | `review.verdict` |
| File | `.factory/reviews/<pr>/<sha>.json` |
| Class | snap, written once |
| Writer | Review Lead (`celestia review verdict`) |
| Module | `story` |
| Schema | [`P_VERDICT`](P_VERDICT.schema.json); record schema [`review.verdict.schema.json`](review.verdict.schema.json) |
| Written when | The reviewer finished one PR SHA (AD-21, D5). |
| Read by | The DM (inbox); the runner's grade and its approval question. |
| Requirements | FR-9, FR-10, AD-21 |

## Fields

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| **Envelope** |  |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` |  | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` |  | string (date) | Yes | When the writer appended it |
| `agent` |  | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` |  | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` |  | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_VERDICT** |  |  |  | Review Lead verdict for one PR SHA (AD-21). Snapshot file, written once |
| `story_id` |  | string (storyId) | No | Absent for a `plan/*` PR, which is keyed by `pr` and `sha` (AD-21) |
| `pr` |  | integer (prNumber) | Yes | GitHub pull request number |
| `sha` |  | string (sha) | Yes | Full git commit SHA |
| `verdict` |  | string | Yes | Review Lead verdict. Values: `approve`, `send-back` |
| `review_url` |  | string (url) | Yes | The GitHub review that carries the inline comments (D5) |
| `findings` |  | array of object | Yes |  |
|  | `n` | integer | Yes |  |
|  | `path` | string | No |  |
|  | `line` | integer | No |  |
|  | `severity` | string | Yes | Values: `blocking`, `should-fix`, `suggestion` |
|  | `breaking` | boolean | No | true: the change breaks code or stored data that exists (FR-33). Such a finding raises a risk flag, also after it is settled; absent means false |
|  | `cites` | string | Yes | Blueprint section, Story criterion or failed holdout scenario id |
|  | `text` | string (text) | Yes |  |
|  | `comment_id` | integer | No | GitHub review-comment id of this finding's inline comment; a reply names that thread |
| `explanation` |  | changeExplanation | No | What the PR changes, for the User; the approval question shows it. Present on an `approve` with a `story_id` |

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| A different `request_id` writes a PR SHA that already has a verdict | Refuse; answering the first verdict would tell the Review Lead its new verdict was posted | `CF104` |
| CI or the App Validator has not passed at this SHA | Refuse | `CF304` |

## Examples

### Send back

```json
{
  "id": "0199a6f0-0025-7000-8000-000000000025",
  "time": "2026-11-02T09:00:00Z",
  "agent": "review-lead",
  "kind": "review.verdict",
  "request_id": "review-lead:verdict:42:3f9a1c2b7d4e",
  "story_id": "1-2",
  "pr": 42,
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "verdict": "send-back",
  "review_url": "https://github.com/tannt/shop/pull/42#pullrequestreview-1000",
  "findings": [
    {
      "n": 1,
      "path": "src/auth/lock.py",
      "line": 18,
      "severity": "blocking",
      "cites": "PRD FR-12 AC2",
      "text": "The lock never ends; FR-12 AC2 says the User decides the unlock rule."
    },
    {
      "n": 2,
      "path": "src/auth/lock.py",
      "line": 7,
      "severity": "should-fix",
      "cites": "architecture §4.3",
      "text": "Keep the counter in the session store, not a new table."
    }
  ]
}
```

### Approve

```json
{
  "id": "0199a6f0-0026-7000-8000-000000000026",
  "time": "2026-11-02T10:00:00Z",
  "agent": "review-lead",
  "kind": "review.verdict",
  "request_id": "review-lead:verdict:42:9d2e",
  "story_id": "1-2",
  "pr": 42,
  "sha": "9d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e",
  "verdict": "approve",
  "review_url": "https://github.com/tannt/shop/pull/42#pullrequestreview-1002",
  "findings": [],
  "explanation": {
    "headline": "A person who types a wrong password five times can sign in again after 15 minutes.",
    "before": [
      "5 wrong passwords",
      "The account is locked",
      "It stays locked"
    ],
    "after": [
      "5 wrong passwords",
      "The account is locked",
      "It opens after 15 minutes"
    ],
    "changes": [
      {
        "what": "The lock ends after 15 minutes",
        "why": "The product rule asks for it, and the old lock never ended"
      },
      {
        "what": "The count of wrong passwords starts again after a good sign-in",
        "why": "Old mistakes must not lock a person who signed in correctly"
      }
    ],
    "watch_out": "Tested with a simulated clock only."
  }
}
```
