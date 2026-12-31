# `agent.inbox`

| Item | Value |
| --- | --- |
| Method | `agent.inbox` |
| Command | `celestia inbox` (JSON on stdin; `celestia inbox --help` prints this contract) |
| Description | Take the work and notices waiting for you. Call it after every '[factory-wake]' doorbell. |
| Group | talk |
| Called by | every Role |
| Handled by | `talk` · `TalkController` → `ReadInboxUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.inbox` |
| Schema | [`agent.inbox.schema.json`](agent.inbox.schema.json) |
| Requirements | FR-34, AD-12, D10 |

## Request

No fields.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `items` |  | array of object | Yes |  |
|  | `id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
|  | `time` | string (date) | Yes | ISO-8601 UTC |
|  | `item` | string | Yes |  |
|  | `ref` | string | Yes |  |
|  | `summary` | string | Yes |  |
|  | `text` | string | No | The User's own words for a `user-reply`, `user-review` or `user-issue` item, as written on GitHub, cut at 4000 characters; `ref` keeps the link (CAP-11) |
|  | `detail` | string | No | On the Delivery Manager's item about a red check: the failing check's summary and the last lines of its output; `ref` keeps the check link (Story 9.12). On the Operations Director's `daily-review` item: the list of open shared PRs that wait to merge. Cut at 4000 characters |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| failed | CF301 | `LOCK_TIMEOUT` | The inbox file stayed locked |

## Examples

### One item

**Command**

```sh
celestia inbox <<'JSON'
{}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.inbox", "params": {}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "items": [
      {
        "id": "0199a6f0-0700-7000-8000-000000000700",
        "time": "2026-11-02T09:00:00Z",
        "item": "help-reply",
        "ref": "0199a6f0-0100-7000-8000-000000000100",
        "summary": "Sucrose answered your question about the test database."
      }
    ]
  }
}
```

### Nothing waiting

**Command**

```sh
celestia inbox <<'JSON'
{}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.inbox", "params": {}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Nothing waiting",
  "data": {
    "items": []
  }
}
```
