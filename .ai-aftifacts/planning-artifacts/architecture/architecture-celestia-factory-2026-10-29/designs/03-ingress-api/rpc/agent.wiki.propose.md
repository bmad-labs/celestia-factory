# `agent.wiki.propose`

| Item | Value |
| --- | --- |
| Method | `agent.wiki.propose` |
| Command | `celestia wiki propose` (JSON on stdin; `celestia wiki propose --help` prints this contract) |
| Description | File a Wiki Proposal for the Librarian: new knowledge for the Factory Wiki, with evidence for a lesson. |
| Group | wiki |
| Called by | every Role |
| Handled by | `knowledge` · `KnowledgeController` → `ProposeWikiChangeUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.wiki.propose` |
| Schema | [`agent.wiki.propose.schema.json`](agent.wiki.propose.schema.json) |
| Requirements | FR-22 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `slug` | string | Yes | File name of the proposal |
| `topic` | string | Yes |  |
| `text` | string (text) | Yes | Markdown body of the proposal |
| `evidence` | array (refs) | No | Paths or links, only when the entry is about a file; file content is never pasted |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `proposal_path` | string | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF103 | `HOLDOUT_PATH_REFUSED` | The text or a ref points into the holdout folder |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Propose

**Command**

```sh
celestia wiki propose <<'JSON'
{"request_id": "delivery-manager:wiki-propose:test-users", "slug": "test-users", "topic": "test users", "text": "Use the App Validator's seed user in e2e tests.", "evidence": ["https://github.com/tannt/shop/pull/42"]}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.wiki.propose", "params": {"request_id": "delivery-manager:wiki-propose:test-users", "slug": "test-users", "topic": "test users", "text": "Use the App Validator's seed user in e2e tests.", "evidence": ["https://github.com/tannt/shop/pull/42"]}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-0600-7000-8000-000000000600",
    "proposal_path": "wiki-proposals/test-users.md"
  }
}
```
