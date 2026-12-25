# `agent.pr.close`

| Item | Value |
| --- | --- |
| Method | `agent.pr.close` |
| Command | `celestia pr close` (JSON on stdin; `celestia pr close --help` prints this contract) |
| Description | Close your own pull request without a merge and say why on it. The Delivery Manager also closes a Story PR. |
| Group | github |
| Called by | `po`, `architect`, `delivery-manager`, `operations-director` |
| Handled by | `github_writes` · `GithubWritesController` → `ClosePrUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.pr.close` |
| Schema | [`agent.pr.close.schema.json`](agent.pr.close.schema.json) |
| Requirements | FR-8, FR-20, AD-23 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `request_id` | string (requestId) | Yes | Idempotency key you choose, unique per call. Retry with the same key after a cut call |
| `number` | integer (prNumber) | Yes | GitHub pull request number |
| `reason` | string (text) | Yes | Why the PR is not needed, in plain words. The runner posts it as the last comment |
| `replaced_by` | integer (prNumber) | No | The PR that now carries the work, if there is one |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `pr` | integer (prNumber) | Yes | GitHub pull request number |
| `url` | string (url) | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, the reason mentions the User or holds a raw record id, the PR is merged, or a question on it still waits for the User |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Your Role cannot call this command |
| refused | CF303 | `NOT_OWNER` | Another Agent or the User opened this PR |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused, or the PR does not exist |

## Examples

### A newer Proposal replaces this one

**Command**

```sh
celestia pr close <<'JSON'
{"request_id": "operations-director:close:42", "number": 42, "reason": "A newer Proposal holds this change.", "replaced_by": 57}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.pr.close", "params": {"request_id": "operations-director:close:42", "number": 42, "reason": "A newer Proposal holds this change.", "replaced_by": 57}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "pr": 42,
    "url": "https://github.com/acme/shop/pull/42"
  }
}
```
