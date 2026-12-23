# `control.start`

| Item | Value |
| --- | --- |
| Method | `control.start` |
| Description | Start the Factory on the product's Blueprint, or resume a stopped one. The Blueprint check reads the factory.toml [layout] parts in the product checkout and on staging; a blueprint_path replaces the planning folder as the base of the default part globs for this start only. |
| Group | control |
| Called by | `user` |
| Handled by | `control` · `ControlController` → `StartFactoryUseCase` |
| Protocol file | [`openrpc.json`](openrpc.json) `control.start` |
| Schema | [`control.start.schema.json`](control.start.schema.json) |
| Requirements | FR-1, AD-22 |

## Request

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `product_path` | string | No | Absolute path of the User's product checkout root; the CLI sends it when it runs inside the repo |
| `blueprint_path` | string | No | Optional absolute Blueprint folder for this start's check; without it the check reads [layout] |
| `blueprint_relative_path` | string | No | The Blueprint path below the repo root; omitted when it sits outside the repo |

## Result

Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:

| Field | | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `state` |  | string | Yes | Values: `running`, `paused`, `stopped` |
| `summary` |  | string | Yes | Plain words for the User |
| `agents` |  | array of object | Yes |  |
|  | `agent_id` | string (agentId) | Yes | Fixed Agent id (AD-2). Never a display name |
|  | `display_name` | string | Yes |  |
|  | `status` | string | Yes | Values: `idle`, `busy`, `waiting`, `blocked`, `down` |
|  | `hold` | boolean | Yes |  |
| `budget_used` |  | number | Yes | Share of today's budget, 0 to 1 |
| `open_escalations` |  | integer | Yes |  |

## Errors

In the order the handler checks them.

| Status | Code | Name | When |
| --- | --- | --- | --- |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Called from inside an Agent session: only the User controls the Factory |
| invalid | CF101 | `INPUT_INVALID` | Input does not match the schema, names neither product_path nor blueprint_path, or a path is not an absolute folder |
| refused | CF604 | `CONFIG_MISSING` | A required setting or Blueprint part is missing |
| refused | CF608 | `CONFIG_INVALID` | A setting is invalid: wrong value, unknown key, or missing Profile or Term Set file |
| refused | CF605 | `CLAUDE_VERSION_MISMATCH` | claude version differs from the pin |
| refused | CF609 | `STAGING_CONFLICT` | main does not merge into staging; the merge is aborted |
| refused | CF602 | `SESSION_RUNNING` | A live process already holds the session id of a shared Agent |
| refused | CF603 | `NAME_TAKEN` | Another live session uses the display name of a shared Agent |
| failed | CF606 | `SMOKE_TEST_FAILED` | Upgrade smoke test failed |

## Examples

### Start

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.start", "params": {"product_path": "/Users/you/Projects/shop"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "ok",
  "code": "CF000",
  "message": "Done",
  "data": {
    "state": "running",
    "summary": "Started. The PO is reading the Blueprint.",
    "agents": [],
    "budget_used": 0,
    "open_escalations": 0
  }
}
```

### Budget not set

**On the socket**

```json
{"jsonrpc": "2.0", "id": 7, "method": "control.start", "params": {"product_path": "/Users/you/Projects/shop", "blueprint_path": "/Users/you/Projects/shop/.ai-artifacts/planning-artifacts", "blueprint_relative_path": ".ai-artifacts/planning-artifacts"}}
```

**Result** (stdout, and the JSON-RPC `result`)

```json
{
  "status": "refused",
  "code": "CF604",
  "message": "A required setting is empty: budget_usd_per_day"
}
```
