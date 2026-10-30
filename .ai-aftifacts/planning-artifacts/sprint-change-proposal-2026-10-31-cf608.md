# Sprint Change Proposal — CF608 CONFIG_INVALID

- Date: 2026-10-31
- Trigger: Story 1.3 planning (`.ai-aftifacts/implementation-artifacts/spec-1-3-validated-factory-settings.md`)
- Mode: Batch
- Status: Approved by the User, 2026-10-31; doc edits applied
- Scope: Minor

## 1. Issue Summary

`error-codes.md` has one config code: `CF604 CONFIG_MISSING`, "A required setting is empty". A setting that is wrong, not empty, has no code. Examples: a wrong type (`max_labs = "five"`), an unknown key, a missing Profile or Term Set file, `allow_main_merge = true`. Every Factory outcome must carry a code, so Story 1.3 cannot report these. The User decided (2026-10-31): add `CF608 CONFIG_INVALID`, status `refused`, exit 3.

## 2. Impact Analysis

- **Epic 1:** Story 1.3 (config load) and Story 1.7 (start checks) name the new code.
- **Design:** `error-codes.md` (new row), `configuration.md` (intro), `modules.md` (`StartFactoryUseCase`), `03-ingress-api/_api.json` (`control.start` errors, then re-render).
- **PRD and spine:** no change. The spine says only that the Factory refuses to start on bad config.
- **Code:** `utils/error_codes.py` gets the row in Story 1.3. No other code exists yet.

## 3. Recommended Approach

Direct Adjustment. Add one code, and name it where `CF604` is named for config. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/01-project-structure/error-codes.md` — new row after CF607

```
| refused | CF608 | `CONFIG_INVALID` | A setting has a wrong value, an unknown key, or a missing Profile or Term Set file; the message names the file and key; fix it by a PR and start again | `start`, deploy |
```

### 4.2 `epics.md` — Story 1.3

OLD:
```
**Then** each file is validated against its schema in `designs/06-data-modeling/` and returned as a typed, read-only `Config`
```
NEW:
```
**Then** each file is validated against its schema in `designs/06-data-modeling/` and returned as a typed, read-only `Config`
**And** a value that breaks its schema, an unknown key, or a missing Profile or active Term Set file fails with `CF608` and a message that names the file and key
```

OLD: `**Then** the load fails with a message that these are post-MVP`
NEW: `**Then** the load fails with `CF608` and a message that these are post-MVP`

### 4.3 `epics.md` — Story 1.7

OLD: `**Given** a required setting is empty (`CF604`; stack settings that are not set do not refuse the start, D28), or`
NEW: `**Given** a required setting is empty (`CF604`; stack settings that are not set do not refuse the start, D28), a setting is invalid (`CF608`), or`

### 4.4 `designs/01-project-structure/configuration.md` — intro

OLD: `key refuses the start with `CF604`.`
NEW: `key refuses the start with `CF604`; a wrong value, an unknown key or a missing Profile or Term Set file with `CF608`.`

### 4.5 `designs/01-project-structure/modules.md` — `StartFactoryUseCase`

OLD: `Validates config (`CF604`), the Claude Code pin`
NEW: `Validates config (`CF604`, `CF608`), the Claude Code pin`

### 4.6 `designs/03-ingress-api/_api.json` — `control.start` errors

Add after `CF604`: `["CF608", "A setting is invalid: wrong value, unknown key, or missing Profile or Term Set file"]`. Then run `python3 tools/render_api.py` to regenerate `rpc/control.start.*` and `rpc/openrpc.json`.

### 4.7 Architecture `.memlog.md`

One decision line for CF608.

## 5. Implementation Handoff

- **Scope:** Minor. The developer applies the edits above, then Story 1.3 adds `CF608` to `utils/error_codes.py`.
- **Success:** `test_error_codes.py` (which parses `error-codes.md`) passes with the new row; `render_api.py` runs clean; Story 1.3 tests show `CF608` for each invalid-setting case.
