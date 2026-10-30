# `agent.handover.write`

| Item | Value |
| --- | --- |
| Method | `agent.handover.write` |
| Command | `celestia handover write` (JSON on stdin; `celestia handover write --help` prints this contract) |
| Description | Write your Handover Note, or a state checkpoint when the runner asks for one. Your next session (or this one after a compaction) reads it first. |
| Group | memory |
| Called by | every Role |
| Handled by | `memory` · `MemoryController` → `WriteHandoverUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.handover.write` |
| Schema | [`agent.handover.write.schema.json`](agent.handover.write.schema.json) |
| Requirements | FR-35, AD-1, D23 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `scope` | string | Yes | checkpoint: your state before an active compaction (D23). Values: `epic`, `story`, `checkpoint` |
| `work_unit` | string (workUnit) | No | Work unit id: epic-<N> or spec-<slug> (the Factory's Epic) |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `text` | string (text) | Yes | Markdown with the FR-35 headings for your Role |

Conditional rules:

- When `scope` is `epic`: `work_unit` required.
- When `scope` is `story`: `story_id` required.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Story end

**Command**

```sh
celestia handover write <<'JSON'
{"request_id": "lab-1-dev:handover:1-2", "scope": "story", "story_id": "1-2", "text": "Story 1-2 is in review at 3f9a1c2. Next Story: reuse the counter helper in auth/lock.py."}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.handover.write", "params": {"request_id": "lab-1-dev:handover:1-2", "scope": "story", "story_id": "1-2", "text": "Story 1-2 is in review at 3f9a1c2. Next Story: reuse the counter helper in auth/lock.py."}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0007-7000-8000-000000000007"
  }
}
```

### Checkpoint

**Command**

```sh
celestia handover write <<'JSON'
{"request_id": "delivery-manager:checkpoint:0003", "scope": "checkpoint", "text": "## Doing\n- merging 1-2\n## Next\n- claim 1-3"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.handover.write", "params": {"request_id": "delivery-manager:checkpoint:0003", "scope": "checkpoint", "text": "## Doing\n- merging 1-2\n## Next\n- claim 1-3"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0800-7000-8000-000000000800"
  }
}
```
