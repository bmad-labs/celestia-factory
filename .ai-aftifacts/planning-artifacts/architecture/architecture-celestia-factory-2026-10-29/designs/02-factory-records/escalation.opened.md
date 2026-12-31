# `escalation.opened` — Escalation Opened

| Item | Value |
| --- | --- |
| Kind | `escalation.opened` |
| File | `.factory/escalations.jsonl` |
| Class | log |
| Writer | DM, Review Lead or Operations Director (`celestia escalation open`) |
| Module | `help` |
| Schema | [`P_ESCALATION_OPENED`](P_ESCALATION_OPENED.schema.json); record schema [`escalation.opened.schema.json`](escalation.opened.schema.json) |
| Written when | A comment on a PR, or a GitHub issue when the question is about no PR, now asks the User one question (FR-17). |
| Read by | The runner (deadline clock); the opener; SM-1. |
| Requirements | FR-17, FR-20, SM-1 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_ESCALATION_OPENED** |  |  | A structured question to the User (FR-17). A question about a PR is a comment on that PR, assigned to the User, and `issue` holds the PR number, so `issue` equals `pr`. A question about no PR is a GitHub issue assigned to the User. An older record that names a `pr` and another `issue` stays on that issue until it closes. Two `escalation.opened` records may share one `issue`: when a Silver PR is graded again at a new SHA, the runner asks again on the PR and closes the earlier record with `escalation.closed` outcome `superseded by <sha12>`. No close of a record closes the PR. A record written before the shared layout has no `work`, `steps`, `current_step`, `option_effects` or `recommended_option`; a reader accepts it without them |
| `issue` | integer (issueNumber) | Yes | The number of the PR or the issue that holds the question; equal to `pr` when the question is on the PR |
| `work` | string (text) | No | What the Factory was doing, from zero, in plain words. It stands below the question |
| `question` | string | Yes | Plain-words question |
| `context` | string (text) | Yes | The problem in plain words; code quoted inline (FR-20) |
| `steps` | array of string | No | Short plain step labels in order. The runner draws the picture from them; send no Mermaid text |
| `current_step` | integer | No | The number in `steps`, from 1, where the work is now |
| `options` | array of string | Yes |  |
| `option_effects` | array of string | No | What happens after each reply, one per option, in the order of `options` |
| `recommended_option` | integer | No | The number in `options`, from 1, that you recommend |
| `recommendation` | string | Yes | The reason for the recommended reply |
| `default` | string | Yes | What the Factory does if the deadline passes |
| `default_safe` | boolean | Yes | Only a safe default is used after the deadline |
| `deadline` | string (date) | Yes | 24 h after opening unless stated |
| `details` | string (text) | No | Ids, SHAs and raw facts for the collapsed `Technical details` block; the only field that may hold them |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `pr` | integer (prNumber) | No | The PR the Escalation is about: the Silver PR, or the Story PR for a rescue |
| `sha` | string (sha) | No | The graded SHA the Escalation is about: the Silver SHA, or the Story PR head for a rescue |
| `help_id` | string (uuid7) | No | The Help Request it came from |
| `escalation_kind` | string | Yes | Why the User is asked. Values: `decision`, `rescue`, `silver-review` |

Conditional rules:

- When `escalation_kind` is `silver-review`: `pr`, `sha` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### Rescue after 5 cycles

```json
{
  "id": "0199a6f0-0200-7000-8000-000000000200",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "escalation.opened",
  "request_id": "delivery-manager:escalation:1-2:rescue",
  "issue": 42,
  "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?",
  "context": "PR 42 failed review 5 times. The Review Lead reads PRD FR-12 as admin-only; the Lab built a timer:\n```py\nif attempts >= 5: lock_until = now + timedelta(minutes=15)\n```",
  "options": [
    "Unlock after 15 minutes",
    "Admin unlocks only"
  ],
  "recommendation": "Unlock after 15 minutes",
  "default": "Story 1-2 waits; other Stories go on",
  "default_safe": false,
  "deadline": "2026-11-03T09:00:00Z",
  "story_id": "1-2",
  "pr": 42,
  "escalation_kind": "rescue"
}
```
