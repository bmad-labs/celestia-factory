# `agent.worktree.list`

| Item | Value |
| --- | --- |
| Method | `agent.worktree.list` |
| Command | `celestia worktree list` (JSON on stdin; `celestia worktree list --help` prints this contract) |
| Description | Shared Agents: list every Lab worktree, with its Story, branch, HEAD and whether it has uncommitted work. Read them; never write them. |
| Group | story |
| Called by | `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director` |
| Handled by | `story` · `StoryController` → `ListWorktreesUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `agent.worktree.list` |
| Schema | [`agent.worktree.list.schema.json`](agent.worktree.list.schema.json) |
| Requirements | FR-7, FR-27, AD-8 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `lab_id` | string (labId) | No | Lab slot id, never reused in a project |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `worktrees` |  | array of object | Yes |  |
|  | `path` | string | Yes |  |
|  | `owner` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
|  | `lab_id` | string (labId) | No | Lab slot id, never reused in a project |
|  | `story_id` | string (storyId) | No | Factory Story id: project flow <epic>-<story>, quick flow <spec-slug>.<id> (AD-6) |
|  | `branch` | string | Yes |  |
|  | `head` | string (sha) | Yes | Full git commit SHA |
|  | `dirty` | boolean | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF207 | `SESSION_NOT_FACTORY` | The caller is not inside a session the runner started |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Lab Agents cannot list other Labs |
| failed | CF611 | `COMMAND_NOT_BUILT` | This command is not built yet |

## Examples

### Lab 1

**Command**

```sh
celestia worktree list <<'JSON'
{"lab_id": "lab-1"}
JSON
```

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "agent.worktree.list", "params": {"lab_id": "lab-1"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "worktrees": [
      {
        "path": "/Users/tannt/.celestia/tannt-shop/work/lab-1/story-1-2",
        "owner": "lab-1-dev",
        "lab_id": "lab-1",
        "story_id": "1-2",
        "branch": "story/1-2-login-lockout",
        "head": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "dirty": false
      }
    ]
  }
}
```
