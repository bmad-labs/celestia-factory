# `agent.diary.add`

| Item | Value |
| --- | --- |
| Method | `agent.diary.add` |
| Command | `celestia diary add` (JSON on stdin; `celestia diary add --help` prints this contract) |
| Description | Add one entry to your own Diary: a journal step, a decision with its reason, or a lesson. |
| Group | memory |
| Called by | every Role |
| Handled by | `memory` · `MemoryController` → `AddDiaryEntryUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.diary.add` |
| Schema | [`agent.diary.add.schema.json`](agent.diary.add.schema.json) |
| Requirements | FR-21, NFR-6 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `entry` | string | Yes | Values: `journal`, `decision`, `lesson` |
| `text` | string (text) | Yes | The entry, in plain words |
| `reason` | string | No | Required for a decision |
| `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
| `refs` | array (refs) | No | Paths or links, only when the entry is about a file; file content is never pasted |

Conditional rules:

- When `entry` is `decision`: `reason` required.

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

### Decision

**Command**

```sh
celestia diary add <<'JSON'
{"request_id": "delivery-manager:diary:0042", "entry": "decision", "text": "Re-dispatch Story 1-2 with the lock counter in the session store.", "reason": "Review finding 2 cites architecture §4.3.", "story_id": "1-2"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.diary.add", "params": {"request_id": "delivery-manager:diary:0042", "entry": "decision", "text": "Re-dispatch Story 1-2 with the lock counter in the session store.", "reason": "Review finding 2 cites architecture §4.3.", "story_id": "1-2"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0002-7000-8000-000000000002"
  }
}
```

### Decision without reason

**Command**

```sh
celestia diary add <<'JSON'
{"request_id": "delivery-manager:diary:0043", "entry": "decision", "text": "Skip the audit table."}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.diary.add", "params": {"request_id": "delivery-manager:diary:0043", "entry": "decision", "text": "Skip the audit table."}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "invalid",
  "code": "CF101",
  "message": "reason is required for a decision; add it and call again"
}
```
