# `agent.wiki.write`

| Item | Value |
| --- | --- |
| Method | `agent.wiki.write` |
| Command | `celestia wiki write` (JSON on stdin; `celestia wiki write --help` prints this contract) |
| Description | Replace one Wiki page and log the change. Factory Wiki: the Librarian only. A Lab Wiki: that Lab's Agents and the Delivery Manager (shared, FR-22). |
| Group | wiki |
| Called by | `operations-director`, `delivery-manager`, `dev`, `validator` |
| Handled by | `knowledge` · `KnowledgeController` → `WriteWikiPageUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.wiki.write` |
| Schema | [`agent.wiki.write.schema.json`](agent.wiki.write.schema.json) |
| Requirements | FR-22, AD-11 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `wiki` | string | Yes | factory, or a Lab id for a Lab Wiki |
| `page` | string | Yes | Page path inside the wiki |
| `text` | string (text) | Yes | Full new page |
| `log_line` | string | Yes | One line for log.md |
| `closes` | array of string (uuid7) | No | Wiki Proposal record ids |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `path` | string | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| invalid | CF104 | `REQUEST_ID_REUSED` | Request id reused with other input |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Factory Wiki and you are not the Librarian, or a Lab Wiki that is not your Lab's |
| refused | CF103 | `HOLDOUT_PATH_REFUSED` | The page holds a holdout path |
| failed | CF301 | `LOCK_TIMEOUT` | The record file stayed locked |

## Examples

### Librarian writes

**Command**

```sh
celestia wiki write <<'JSON'
{"request_id": "operations-director:wiki:testing-test-users", "wiki": "factory", "page": "testing/test-users.md", "text": "# Test users\n\nUse the App Validator's seed user...", "log_line": "testing/test-users: new page from proposal test-users", "closes": ["0199a6f0-0600-7000-8000-000000000600"]}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.wiki.write", "params": {"request_id": "operations-director:wiki:testing-test-users", "wiki": "factory", "page": "testing/test-users.md", "text": "# Test users\n\nUse the App Validator's seed user...", "log_line": "testing/test-users: new page from proposal test-users", "closes": ["0199a6f0-0600-7000-8000-000000000600"]}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "path": "wiki/testing/test-users.md"
  }
}
```

### Wrong Role

**Command**

```sh
celestia wiki write <<'JSON'
{"request_id": "lab-1-dev:wiki:x", "wiki": "factory", "page": "x.md", "text": "x", "log_line": "x"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.wiki.write", "params": {"request_id": "lab-1-dev:wiki:x", "wiki": "factory", "page": "x.md", "text": "x", "log_line": "x"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF201",
  "message": "Your Role cannot use this command"
}
```

### Lab Agent final save

**Command**

```sh
celestia wiki write <<'JSON'
{"request_id": "lab-1-validator:wiki:testing-seed-user", "wiki": "lab-1", "page": "testing/seed-user.md", "text": "# Seed user\n\nHoldout runs and e2e tests share the validator's seed user.", "log_line": "testing/seed-user: why tests share one seed user"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.wiki.write", "params": {"request_id": "lab-1-validator:wiki:testing-seed-user", "wiki": "lab-1", "page": "testing/seed-user.md", "text": "# Seed user\n\nHoldout runs and e2e tests share the validator's seed user.", "log_line": "testing/seed-user: why tests share one seed user"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "path": "labs/lab-1/wiki/testing/seed-user.md"
  }
}
```
