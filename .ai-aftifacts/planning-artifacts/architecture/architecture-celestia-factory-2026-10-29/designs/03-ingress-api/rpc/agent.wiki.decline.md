# `agent.wiki.decline`

| Item | Value |
| --- | --- |
| Method | `agent.wiki.decline` |
| Command | `celestia wiki decline` (JSON on stdin; `celestia wiki decline --help` prints this contract) |
| Description | Decline one open Wiki Proposal with a reason, so the proposer learns why the lesson does not enter the Factory Wiki. The Librarian only. |
| Group | wiki |
| Called by | `operations-director` |
| Handled by | `knowledge` · `KnowledgeController` → `DeclineWikiProposalUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.wiki.decline` |
| Schema | [`agent.wiki.decline.schema.json`](agent.wiki.decline.schema.json) |
| Requirements | FR-22 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `proposal_id` | string (uuid7) | Yes | The `wiki.proposed` record id of the proposal |
| `reason` | string | Yes | Why the lesson does not enter the Factory Wiki, in plain words |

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
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, or the proposal is unknown or already closed |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Your Role cannot use this command |

## Examples

### Decline a lesson without evidence

**Command**

```sh
celestia wiki decline <<'JSON'
{"request_id": "operations-director:wiki-decline:test-users", "proposal_id": "0199a6f0-0600-7000-8000-000000000600", "reason": "The lesson links no Decision Record, issue or merged PR, so it stands on nothing"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.wiki.decline", "params": {"request_id": "operations-director:wiki-decline:test-users", "proposal_id": "0199a6f0-0600-7000-8000-000000000600", "reason": "The lesson links no Decision Record, issue or merged PR, so it stands on nothing"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "record_id": "0199a6f0-002e-7000-8000-00000000002e"
  }
}
```
