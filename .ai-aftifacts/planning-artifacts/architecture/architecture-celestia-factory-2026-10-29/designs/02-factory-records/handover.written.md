# `handover.written` — Handover Written

| Item | Value |
| --- | --- |
| Kind | `handover.written` |
| File | `.factory/<agent-dir>/handover/notes.jsonl` |
| Class | log |
| Writer | owner Agent (`celestia handover write`) |
| Module | `memory` |
| Schema | [`P_HANDOVER`](P_HANDOVER.schema.json); record schema [`handover.written.schema.json`](handover.written.schema.json) |
| Written when | The DM or Review Lead before an Epic restart, a Dev Agent at the end of a Story session, or any Agent as a state checkpoint before an active compaction (D23) wrote what must carry on. |
| Read by | The next session of the same Agent, first thing at boot (FR-35); the same session after a compaction (checkpoint); the runner, which compacts only after it sees the checkpoint. |
| Requirements | FR-35, AD-1, D23 |

## Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| **Envelope** |  |  | [`_envelope.schema.json`](_envelope.schema.json) |
| `id` | string (uuid7) | Yes | Record id (UUIDv7) |
| `time` | string (date) | Yes | When the writer appended it |
| `agent` | string (writerId) | Yes | The writer: the caller's fixed id, bound by its process tree (AD-2), or runner. Never taken from command input |
| `kind` | string | Yes | Record kind; the code in the canon Record catalog |
| `request_id` | string (requestId) | Yes | Idempotency key. A second write with the same key and the same fields returns the first record |
| **P_HANDOVER** |  |  | Handover Note (FR-35) or state checkpoint (D23): what the next session, or the same session after compaction, must carry on. Free text under fixed headings |
| `scope` | string | Yes | epic: DM or Review Lead restart; story: end of a Dev Agent Story session; checkpoint: state saved before an active compaction (D23). Values: `epic`, `story`, `checkpoint` |
| `work_unit` | string (workUnit) | No | The work unit that ends (scope epic) |
| `story_id` | string (storyId) | No | The Story whose session ends (scope story) |
| `text` | string (text) | Yes | Markdown with the FR-35 headings for the Role |

Conditional rules:

- When `scope` is `epic`: `work_unit` required.
- When `scope` is `story`: `story_id` required.

## Errors

| Case | Handling | Code |
| --- | --- | --- |
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |

## Examples

### DM at the end of epic-1

```json
{
  "id": "0199a6f0-0006-7000-8000-000000000006",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "handover.written",
  "request_id": "delivery-manager:handover:epic-1",
  "scope": "epic",
  "work_unit": "epic-1",
  "text": "## In progress\n- none\n## Open help and escalations\n- none\n## Decisions\n- lock counter lives in the session store (diary decision 0042)\n## Lessons and risks\n- UI Stories need two Lab loops on average\n## Next start\n- epic-2, Story 2-1"
}
```

### Dev Agent at the end of Story 1-2

```json
{
  "id": "0199a6f0-0007-7000-8000-000000000007",
  "time": "2026-11-02T09:00:00Z",
  "agent": "lab-1-dev",
  "kind": "handover.written",
  "request_id": "lab-1-dev:handover:1-2",
  "scope": "story",
  "story_id": "1-2",
  "text": "Story 1-2 is in review at 3f9a1c2. Next Story: reuse the counter helper in auth/lock.py."
}
```

### Checkpoint before compaction

```json
{
  "id": "0199a6f0-0800-7000-8000-000000000800",
  "time": "2026-11-02T09:00:00Z",
  "agent": "delivery-manager",
  "kind": "handover.written",
  "request_id": "delivery-manager:checkpoint:0003",
  "scope": "checkpoint",
  "text": "## Doing\n- merging 1-2; waiting for the merge outcome\n## Decisions in progress\n- PR 43 Silver: waiting for the User (issue 61)\n## Next\n- claim 1-3 when the budget allows\n## Open threads\n- help 0101 answered; close it"
}
```
