# `agent.records.show`

| Item | Value |
| --- | --- |
| Method | `agent.records.show` |
| Command | `celestia records show` (JSON on stdin; `celestia records show --help` prints this contract) |
| Description | Show one record by id, or one snapshot file (contacts.json, control.json, budget.json, worktrees.json, a review verdict, a Wiki page). |
| Group | read |
| Called by | every Role |
| Handled by | `reading` · `ReadingController` → `ShowRecordUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.records.show` |
| Schema | [`agent.records.show.schema.json`](agent.records.show.schema.json) |
| Requirements | AD-5 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record` | string | No | Values: `diary`, `memory`, `handover`, `sessions`, `inbox`, `channel`, `help`, `escalations`, `decisions`, `run-state`, `holdouts`, `staging-holdouts`, `cost`, `grades`, `readiness`, `requests`, `labs`, `wiki-proposals`, `health`, `alerts`, `sleeps` |
| `id` | string (uuid7) | No | UUIDv7, lower-case hex; sorts by time |
| `path` | string | No | Snapshot path inside .factory/ |

Conditional rules:

- Give exactly one of these sets: `record`, `id`.
- Give exactly one of these sets: `path`.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record` | object | No |  |
| `path` | string | No |  |
| `text` | string | No |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Give id with record, or path |
| invalid | CF102 | `RECORD_UNKNOWN` | Not found |
| refused | CF103 | `HOLDOUT_PATH_REFUSED` | Holdout paths are not served |

## Examples

### Budget

**Command**

```sh
celestia records show <<'JSON'
{"path": "budget.json"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.records.show", "params": {"path": "budget.json"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "path": "budget.json",
    "text": "{\"day\": \"2026-11-02\", \"spent_usd\": 31.4, \"budget_usd\": 80}"
  }
}
```
