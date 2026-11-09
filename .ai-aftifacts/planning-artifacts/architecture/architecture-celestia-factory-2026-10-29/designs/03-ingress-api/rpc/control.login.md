# `control.login`

| Item | Value |
| --- | --- |
| Method | `control.login` |
| Description | Start, answer or cancel the Claude Code login; the User pastes the code the page shows. |
| Group | control |
| Called by | `user` |
| Handled by | `auth` · `AuthController` → `LoginCoordinator` |
| Protocol file | [`openrpc.json`](openrpc.json) `control.login` |
| Schema | [`control.login.schema.json`](control.login.schema.json) |
| Requirements | FR-39, AD-25 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `action` | string | Yes | `start`: run `claude auth login` and answer its URL; `code`: write the pasted code to the waiting login; `status`: read the state; `cancel`: stop the login and clear its state. Values: `start`, `code`, `status`, `cancel`. Values: `start`, `code`, `status`, `cancel` |
| `code` | string | No | The code the login page shows; required with action `code` |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `state` | string | Yes | `verified`: Claude Code is logged in; `pending`: a login waits for a code; `none`: no login waits. Values: `verified`, `pending`, `none`. Values: `verified`, `pending`, `none` |
| `url` | string | No | The authorize URL while a login waits; the User opens it in a browser |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Called from inside an Agent session: only the User controls the Factory |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, or action `code` carries no code |
| refused | CF612 | `LOGIN_REQUIRED` | No login waits, the login expired, or Claude Code did not accept the code |
| failed | CF999 | `UNKNOWN` | `claude auth login` did not start; the runner log has the detail |

## Examples

### Start a login

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.login", "params": {"action": "start"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Sign in at the URL, then run: celestia login --code <code>",
  "data": {
    "state": "pending",
    "url": "https://claude.com/cai/oauth/authorize?state=example"
  }
}
```

### Paste the code

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.login", "params": {"action": "code", "code": "example-code"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Claude Code is logged in.",
  "data": {
    "state": "verified"
  }
}
```

### Cancel the login

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.login", "params": {"action": "cancel"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "The login was cancelled.",
  "data": {
    "state": "none"
  }
}
```

### No login waits

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.login", "params": {"action": "code", "code": "example-code"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF612",
  "message": "No login waits; run `celestia login` first"
}
```
