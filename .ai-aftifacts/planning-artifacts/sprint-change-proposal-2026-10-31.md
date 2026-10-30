# Sprint Change Proposal — Stack presets and Story 1.2 follow-ups

- Date: 2026-10-31
- Trigger: Story 1.2 build (`.ai-aftifacts/implementation-artifacts/spec-1-2-install-the-factory-into-a-product-repo.md`) and its review. The Story is built and not committed.
- Mode: Batch
- Status: Approved by the User, 2026-10-31; doc edits applied
- Scope: Moderate (design and epics text; a small code change in Story 1.2; no new Role)

## 1. Issue Summary

1. **Stack presets.** The User decided (2026-10-31): the installer asks for the product's tech stack preset (`node`, `python`, `go`, `other`). A preset sets every stack-dependent setting: the Quality Contract (`quality.toml`) and `app_start_command` in `factory.toml`. With `other`, these settings stay empty and an Agent sets them on the first start. No design or Story has the presets or that step.
2. **Empty values fail the schemas.** `command = ""` fails `quality.schema.json` (`minLength: 1`). `app_start_command = ""` fails `factory-config.schema.json` (`minLength: 1`) and refuses the start with `CF604`. Either way the start stops before any Agent can set them.
3. **Empty required keys fail the types.** `factory.toml` ships its required keys as `""`. Four are `number`/`integer` in `factory-config.schema.json`. A plain schema check gives a type error, not `CF604` naming the key.
4. **Re-install keeps removed files.** The installer deletes nothing. A Factory file that a later version removes stays in `.factory-runtime/` and can still be imported.
5. **Preset values are a guess.** The `python` and `go` values are not checked against the workflow that runs them (`jscpd` scans `.venv`, Go writes no Cobertura XML, nothing creates `coverage.xml`).

Settings that depend on the User or the account, not on the stack, keep no preset: `budget_usd_per_day`, `user_priorities_path`, `user_github_login`, `github_app_id`, `github_installation_id`, `board_project_number`. An Agent cannot know them, so an empty one still refuses the start with `CF604`. Profiles and Term Sets do not depend on the stack.

## 2. Impact Analysis

- **Epic 1:** Story 1.2 AC (presets, re-install). Story 1.3 AC (empty values, stack settings not set). Story 1.7 AC (`CF604` covers the 6 User keys only). Story 1.2 code changes for items 1 and 4.
- **Epic 3:** Story 3.4 gets one AC: a not-set stack setting makes one `kind: setup` Story.
- **Epic 5:** Story 5.1 gets two ACs: a not-set check, and the shipped presets.
- **PRD:** no change. FR-1 already says that when the repo has no CI or no way for an Agent to start the app, the PO Agent plans setup Stories first.
- **Spine:** no change. "The Factory refuses to start while a required key is empty" still holds; `app_start_command` stops being a required key. The Quality Contract and `factory.toml` stay Protected and change only by a PR the User merges (AD-23 Setup row).
- **Design:** `configuration.md`, `06-data-modeling/quality.schema.json`, `06-data-modeling/factory-config.schema.json`, `designs/README.md` (new D28).
- **No new Role.** The first-start step is the existing setup flow. The PO Agent plans a setup Story, a Lab builds it, and its PR targets `main`, so the User merges it. No Protected file changes without the User.

## 3. Recommended Approach

Direct Adjustment. Add ACs to Stories 1.2, 1.3, 1.7, 3.4 and 5.1, and record D28. Apply items 1 and 4 in the uncommitted Story 1.2 code before its commit. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `epics.md` — Story 1.2

OLD:
```
**And** it writes default config: `factory.toml` (required keys present and empty), one `profiles/<role>.toml` per Role with the spine default Profiles, `term-sets/teyvat.toml` and `term-sets/enterprise.toml` with the PRD §3.1 names and naming prompts, and `quality.toml`
**And** it prints the iTerm2 tmux setting advice once

**Given** the Factory is already installed and the User changed `factory.toml`
**When** the User runs the installer again
**Then** it updates Factory code files and never overwrites the User's config files
```

NEW:
```
**And** it asks for the stack preset (`node`, `python`, `go` or `other`; `--stack <preset>` skips the question; no terminal means `other`) (D28)
**And** it writes default config: `factory.toml` (required keys present and empty, `app_start_command` from the preset), one `profiles/<role>.toml` per Role with the spine default Profiles, `term-sets/teyvat.toml` and `term-sets/enterprise.toml` with the PRD §3.1 names and naming prompts, and `quality.toml` from the preset; with `other` the stack settings are `""` (not set)
**And** it prints the iTerm2 tmux setting advice once

**Given** the Factory is already installed and the User changed `factory.toml`
**When** the User runs the installer again
**Then** it updates Factory code files and never overwrites the User's config files
**And** it replaces the Factory-owned folders (`.factory-runtime/` except `config/`, and each shipped skill folder), so a file removed in the new version is gone
```

Rationale: items 1 and 4. The flag is renamed from `--quality` to `--stack`, because the preset now sets more than the Quality Contract.

### 4.2 `epics.md` — Story 1.3

OLD:
```
**Given** a required key (`budget_usd_per_day`, `user_priorities_path`, `user_github_login`, `github_app_id`, `github_installation_id`, `board_project_number`, `app_start_command`) is empty
**When** config is loaded for a start
**Then** the load fails with `CF604` and a message that names the key
```

NEW:
```
**Given** a required key (`budget_usd_per_day`, `user_priorities_path`, `user_github_login`, `github_app_id`, `github_installation_id`, `board_project_number`) is empty: missing or `""`, whatever its schema type
**When** config is loaded for a start
**Then** the load fails with `CF604` and a message that names the key, before any schema type check

**Given** a stack setting is `""`: `app_start_command`, or the `command` of a `quality.toml` check
**When** config is loaded
**Then** the load passes and `Config` marks that setting not set (D28)
```

Rationale: items 1, 2 and 3.

### 4.3 `epics.md` — Story 1.7

OLD: `**Given** a required setting is empty (`CF604`), or …`
NEW: `**Given** a required setting is empty (`CF604`; stack settings that are not set do not refuse the start, D28), or …`

### 4.4 `epics.md` — Story 3.4 (new AC after the Silver AC)

NEW:
```
**Given** a stack setting is not set (the `other` preset, D28)
**Then** the PO Agent plans one `kind: setup` Story at the front of the build order: read the product repo and set `app_start_command` and every empty Quality Contract command; its PR targets `main`, so the User merges it
```

Rationale: item 1. This is the "Agent sets them on the first start" step, built on the existing setup flow. A not-set `app_start_command` already keeps the repo below Silver.

### 4.5 `epics.md` — Story 5.1 (two new ACs at the end)

NEW:
```
**Given** a check in `quality.toml` has `command = ""`
**Then** the workflow reports that check as failed with "not set", so no PR is Gold until the setup Story sets it (D28)

**Given** the shipped stack presets `node`, `python` and `go`
**Then** each preset's commands produce the result the workflow reads, and a preset is fixed when they do not
```

Rationale: items 1 and 5.

### 4.6 `designs/01-project-structure/configuration.md`

`factory.toml` table, OLD:
```
| `app_start_command` | string | — (required) | How the App Validator starts the app in a Lab worktree (FR-1) |
```
NEW:
```
| `app_start_command` | string | from the stack preset; `""` = not set (D28) | How the App Validator starts the app in a Lab worktree (FR-1) |
```

`quality.toml` table, OLD:
```
| `checks.<name>.command` | string | Lint, types, coverage on changed lines, duplication, architecture rules (AD-18) |
```
NEW:
```
| `checks.<name>.command` | string | Lint, types, coverage on changed lines, duplication, architecture rules (AD-18). From the stack preset; `""` = not set (D28) |
```

New paragraph after the `factory.toml` table:
```
**Stack presets (D28).** The installer asks for the product's stack: `node`, `python`, `go` or `other`. The preset sets
the stack settings: `app_start_command` and the `quality.toml` check commands. `other` leaves them `""` (not set). A
not-set stack setting never refuses the start; the PO Agent plans a setup Story that sets it by a PR to `main`. A
required key that is `""` counts as empty, whatever its type, and refuses the start with `CF604`.
```

### 4.7 `designs/06-data-modeling/` schemas

- `quality.schema.json`, `command`: OLD `{ "type": "string", "minLength": 1 }` → NEW `{ "type": "string", "description": "\"\" = not set; a setup Story sets it (D28)" }`
- `factory-config.schema.json`, `app_start_command`: OLD `{ "type": "string", "minLength": 1 }` → NEW `{ "type": "string", "description": "From the stack preset; \"\" = not set; a setup Story sets it (D28)" }`. It leaves the `required` list.

### 4.8 `designs/README.md` — decision register, new row after D27

```
| D28 | Stack presets: the installer asks for the product's stack (`node`, `python`, `go`, `other`). The preset sets the stack settings: `app_start_command` and the `quality.toml` check commands. `other` leaves them `""` (not set). A not-set stack setting never refuses the start: the PO Agent plans a `kind: setup` Story that reads the repo and sets them, and its PR targets `main`, so the User merges it. Until then CI reports a not-set check as failed "not set". User and account settings keep no preset and still refuse the start with `CF604`. A re-install replaces Factory-owned folders and never touches `config/` | User, 2026-10-31 | `01-project-structure/configuration.md`; `06-data-modeling/quality.schema.json`, `factory-config.schema.json`; epics Stories 1.2, 1.3, 1.7, 3.4, 5.1 |
```

Also:
- `AGENTS.md` lines 304 and 420: "D1 … D27" → "D1 … D28".
- Architecture `.memlog.md`: one decision line.
- `implementation-artifacts/epic-1-context.md`: drop `app_start_command` from the required-key list; add the stack preset rule.

## 5. Implementation Handoff

- **Scope:** Moderate. The developer applies the doc edits above after approval.
- **Story 1.2 (in review, not committed):**
  - Rename `--quality` to `--stack`.
  - Store presets as `installer/presets/<stack>/` with `quality.toml` and the `app_start_command` value.
  - On a first write of `factory.toml`, set `app_start_command` from the preset.
  - On a re-install, replace the `.factory-runtime/` entries except `config/`, and each shipped skill folder.
  - Update the spec Decisions and the tests.
- **Later Stories:** 1.3, 1.7, 3.4 and 5.1 pick up their new ACs when built.
- **Deferred work:** the 5 Story 1.2 entries are closed by this proposal.
- **Success:**
  - Every new AC has a test when its Story is built.
  - `npx celestia-factory install --stack other` gives a start that passes the config load and plans one setup Story.
  - `--stack node` gives a start with `app_start_command` and every quality command set.
