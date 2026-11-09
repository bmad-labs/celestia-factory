# `control.auth`

| Item | Value |
| --- | --- |
| Method | `control.auth` |
| Description | Say whether Claude Code is logged in in the Factory config folder, and name a login that waits. |
| Group | control |
| Called by | `user` |
| Handled by | `auth` · `AuthController` → `LoginCoordinator` |
| Protocol file | [`openrpc.json`](openrpc.json) `control.auth` |
| Schema | [`control.auth.schema.json`](control.auth.schema.json) |
| Requirements | FR-39, AD-25 |

## Request

No fields.

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `state` | string | Yes | `verified`: Claude Code is logged in; `pending`: a login waits for a code; `none`: it is not logged in and no login waits. Values: `verified`, `pending`, `none`. Values: `verified`, `pending`, `none` |
| `url` | string | No | The authorize URL while a login waits; the User opens it in a browser |
| `method` | string | No | How Claude Code says it is authenticated, such as `oauth`, `apiKey` or `none` |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Called from inside an Agent session: only the User controls the Factory |
| failed | CF999 | `UNKNOWN` | `claude auth status` did not answer; the runner log has the detail |

## Examples

### Logged in

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.auth", "params": {}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Claude Code is logged in.",
  "data": {
    "state": "verified",
    "method": "oauth"
  }
}
```

### A login waits

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.auth", "params": {}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Claude Code is not logged in. A login waits.",
  "data": {
    "state": "pending",
    "url": "https://claude.com/cai/oauth/authorize?state=example",
    "method": "none"
  }
}
```
