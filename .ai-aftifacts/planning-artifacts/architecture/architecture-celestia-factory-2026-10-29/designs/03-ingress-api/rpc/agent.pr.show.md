# `agent.pr.show`

| Item | Value |
| --- | --- |
| Method | `agent.pr.show` |
| Command | `celestia pr show` (JSON on stdin; `celestia pr show --help` prints this contract) |
| Description | Read one pull request from GitHub: its state, head SHA, base branch, labels, title, full text and open review findings. |
| Group | github |
| Called by | `delivery-manager`, `review-lead`, `operations-director` |
| Handled by | `github_writes` · `GithubWritesController` → `ShowPrUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.pr.show` |
| Schema | [`agent.pr.show.schema.json`](agent.pr.show.schema.json) |
| Requirements | FR-10, AD-9, AD-16, AD-21 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `number` | integer (prNumber) | Yes | GitHub pull request number |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `pr` |  | integer (prNumber) | Yes | GitHub pull request number |
| `url` |  | string (url) | Yes |  |
| `state` |  | string | Yes | As GitHub answers it: `OPEN`, `CLOSED` or `MERGED` |
| `merged_at` |  | ['string', 'null'] | Yes | Merge time, or null |
| `draft` |  | boolean | Yes |  |
| `head_sha` |  | string (sha) | Yes | Full git commit SHA |
| `head` |  | string | Yes | The PR's branch |
| `base` |  | string | Yes | The branch the PR merges into |
| `labels` |  | array of string | Yes |  |
| `title` |  | string | Yes |  |
| `body` |  | string | Yes | The PR's full text |
| `open_findings` |  | array of object | Yes | The Review Lead's findings that nobody settled, in GitHub's order. One of them blocks the merge (`CF415`) |
|  | `comment_id` | integer | Yes |  |
|  | `url` | string (url) | Yes |  |
|  | `text` | string | Yes |  |
|  | `last_writer` | string | Yes | Agent id, or GitHub login, of the newest comment about this finding |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Your Role cannot call this command |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused, or the PR does not exist |

## Examples

### A Proposal PR

**Command**

```sh
celestia pr show <<'JSON'
{"number": 42}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.pr.show", "params": {"number": 42}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "pr": 42,
    "url": "https://github.com/acme/shop/pull/42",
    "state": "OPEN",
    "merged_at": null,
    "draft": false,
    "head_sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "head": "proposal/shorter-digest",
    "base": "main",
    "labels": [
      "Manual"
    ],
    "title": "Shorter health digest",
    "body": "## What changes\n...",
    "open_findings": [
      {
        "comment_id": 1001,
        "url": "https://github.com/acme/shop/pull/42#discussion_r1001",
        "text": "1. [blocking] FR-25: the text does not say how to undo the change.",
        "last_writer": "operations-director"
      }
    ]
  }
}
```
