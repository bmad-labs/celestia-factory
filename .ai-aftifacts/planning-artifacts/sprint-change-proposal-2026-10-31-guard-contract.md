# Sprint Change Proposal — guard contract

- Date: 2026-10-31
- Status: Proposed by the Story 1.10 build, 2026-10-31; accepted 2026-11-01 (batch, autonomous run)
- Trigger: Story 1.10 build (`.ai-aftifacts/implementation-artifacts/spec-1-10-guards-that-keep-agents-inside-their-lane.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

The design package names the guards but leaves twelve details open. The build chose each one as follows:

1. **The guard file is denied to every Role.** The spec's I/O matrix says a write to `.claude/settings.json` or `.factory-runtime/**` by any Role is denied, and AD-9 says a session that edits its own guard runs the edited guard at once. The Operations Director's Proposal row (AD-23) therefore keeps `.claude/**` outside the settings files, `_bmad/custom/**` and `.github/workflows/**`, and not `.claude/settings*.json` or `.factory-runtime/**`.
2. **`hook.alert` needs a `request_id`.** `P_ALERT` has none, and the envelope requires one. The hook mints it per deny; the spool replay then writes the same id, so a report delivered twice is one record (CF104 idempotency).
3. **The spool drain needs a gate.** A `guard.alert` append creates `gate/state/.factory/`, and a non-empty `gate/` makes the first `git clone` of `PrepareStateUseCase` fail. So `hook.alert` refuses the record (CF601) while `gate/state/` does not exist, the hook spools it, and the runner replays the spool only when the worktree exists. A spool from before the first gate clone waits for the next start.
4. **`HOOK_ANSWER_TIMEOUT` is missing.** `hooks.md` gives the hook's runner call "1 s connect and 2 s answer", but the fixed-timings table has no row for the 2 s.
5. **The hook reads two config keys, not the whole config.** `factory.toml` holds `user_priorities_path` and `factory_wiki_path`; the guard needs both and nothing else. It reads them with `tomllib`, as the CLI reads `open_iterm_on_start` (Story 1.9): a broken `quality.toml`, Profile or Term Set must not deny every write. A `factory.toml` the hook cannot read still refuses the call (CF608), because an unknown wiki path would be a hole.
6. **`shared-domain.md` has no interfaces for the spool.** The spool is `SpoolApi` (`append(report)`, `drain()`), implemented by `SpoolFileApi`.
7. **`modules.md` gives `guarding` no project-guard entry.** `hooks.md` lists the project guard beside the 8 events, not among them. It is therefore a transport over two domain rules (`factory_worktree`, `marker_allows`), not a `GuardingController` method: its process has no `FACTORY_HOME`, so it cannot build the Role use cases.
8. **`DrainSpoolUseCase` calls `RecordAlertUseCase`.** `modules.md` says it "replays `spool/hooks.jsonl` through the use cases above", which is the one place where a use case calls another; the guide's rule is kept everywhere else.
9. **`gh api` writes are found by `-X`/`--method` only.** `gh api -f title=x` and `gh api --input body.json` are writes with no method flag. They stay a known hole of this tripwire, as AD-10 accepts for holdouts: the design rule names only the method flag.
10. **`SessionStart` allows with no `watchPaths` yet.** `hooks.md` says the Role hook answers `watchPaths: [<bell>]`. The bell does not exist until Story 1.12, so the answer today is nothing at all, and Story 1.12 adds the list.
11. **`hook.alert` carries more than its schema declares.** `03-ingress-api/rpc/hook.alert.schema.json` binds `session_id`, `rule`, `tool` and `target`, declares no `agent_id` and no `request_id`, and allows no `data`. The build sends all six params (the caller's ids are rebound anyway) and answers `{recorded, kind, ids}`.
12. **The Delivery Manager row covers the whole `sprint-status.yaml`.** AD-23 names "retro keys in `sprint-status.yaml`". The hook cannot tell a retro key from another key of one file, so the row allows the file.

## 2. Impact Analysis

- **Epic 1:** Story 1.10. Tests do change addresses 1, 2 and 3. Story 1.11–1.15 add the other six events to the same controller.
- **Design:** `05-claude-code-integration/hooks.md` (the guard-file rule, the spool line, the request id, the drain rule, the `SessionStart` answer until Story 1.12), `01-project-structure/shared-domain.md` (`SpoolApi`), `01-project-structure/configuration.md` (`HOOK_ANSWER_TIMEOUT`, the spool drain, the hook's config read), `01-project-structure/modules.md` (`DrainSpoolUseCase` note), `03-ingress-api/rpc/hook.alert.schema.json` (params and `data`), and AD-23's Delivery Manager row.
- **PRD and spine:** no change to FR or NFR text. AD-9 and AD-23 are followed with one narrower Proposal row (item 1); AD-10's accepted risk is unchanged (item 9). Item 12 widens the AD-23 Delivery Manager row within one file the DM already owns.
- **Intent:** no change. Every item adds a decision the intent leaves open; none removes a requirement.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/05-claude-code-integration/hooks.md` — the guard files

Add after the `PreToolUse` row of the Events table:

```
`protected_path` denies `.claude/settings*.json` to every Role, whatever its AD-23 row says: a live session
runs an edited `--settings` file at once (AD-9). `.factory-runtime/**` stays inside the Operations Director's
Proposal row, as AD-23 writes it: the deployed runtime a session runs lives in `~/.celestia/<repo>/runtime/<sha>/`,
not in the worktree. The rest of the Proposal row keeps `.claude/**`, `_bmad/custom/**` and
`.github/workflows/**`.
```

Also amend item 1 of §1: the guard-file narrowing is `.claude/settings*.json` only, and the Operations
Director keeps `.factory-runtime/**`.

### 4.2 `designs/05-claude-code-integration/hooks.md` — the alert and the spool

Add below "Rules for every hook":

```
A `hook.alert` carries `rule`, `agent_id`, `session_id`, `tool`, `target` and the `request_id` the hook minted
for that deny. The spool line is one JSON object `{"method": "hook.alert", "params": {…}}`; a replay writes
the same `request_id`, so a report that arrives twice is one `guard.alert` (CF104), and a report the runner
could not record goes back into the spool for the next drain. While `gate/state/` does not exist, the record
is refused (CF601): it would create `gate/state/.factory/`, and a non-empty `gate/` stops the first `git clone`
of `PrepareStateUseCase`. The runner replays the spool only when `gate/state/` exists.
```

### 4.3 `designs/01-project-structure/shared-domain.md` — the spool interface

Add a row:

```
| `SpoolApi` | `SpoolFileApi` | `append(report)` (`spool/hooks.jsonl`, `flock`, one line), `drain() -> list[dict]` (the complete lines; the file keeps a line still being written) |
```

### 4.4 `designs/01-project-structure/configuration.md` — the fixed timings

Add a row after `RUNNER_ANSWER_TIMEOUT`:

```
| Hook answer wait | 2 s (`HOOK_ANSWER_TIMEOUT`) | A hook answers Claude Code within its 5 s (10 s for `SessionStart`), so its runner call waits 2 s and then decides from local data (D13) |
```

### 4.5 `designs/01-project-structure/modules.md` — `DrainSpoolUseCase`

Add after the use-case table of `observing`:

```
`DrainSpoolUseCase` is the one use case that calls another: it replays each spooled report through
`RecordAlertUseCase`, as the row above says. The runner calls it at start, not on a timer.
```

### 4.6 `designs/01-project-structure/configuration.md` — the config read of a hook

Add below the environment-variable table:

```
A hook reads `user_priorities_path` and `factory_wiki_path` from `factory.toml` with `tomllib`, without the
schema load: a broken `quality.toml`, Profile or Term Set must not deny every write. A `factory.toml` it
cannot read refuses the call (CF608).
```

### 4.7 `designs/05-claude-code-integration/hooks.md` — the `SessionStart` answer before the doorbell

OLD row: `| `SessionStart` | — (all sources) | … | `watchPaths: [<bell>]`, or `continue: false` with `CF207` | `hook.session-start` |`

NEW: add after the table

```
Until Story 1.12 brings the doorbell, the `SessionStart` answer of a Role hook is nothing at all: an
allowed session prints no JSON, and only the refusal prints `continue: false` with `CF207`. Story 1.12
adds `watchPaths: [<bell>]` to the allowed answer.
```

### 4.8 `designs/03-ingress-api/rpc/hook.alert.schema.json` — the request and the result

The build sends and answers more than the schema binds:

- the request also carries `agent_id` and `request_id`. `agent_id` is not trusted: the runner records the
  agent and the session id it bound from the caller's process tree (AD-2). `request_id` makes a spooled
  report that arrives twice one record (CF104);
- `additionalProperties: false` has to allow both, and `agent_id` is required by the hook;
- the `data` of an ok answer is `{recorded, kind, ids}` (`kind` is `guard.alert`, `ids` the record ids),
  where the schema allows `additionalProperties: false` with no property at all.

NEW, in the `else` branch, `request.properties`:

```
"agent_id": { "$ref": "../../06-data-modeling/_common.schema.json#/$defs/agentId", "description": "The reporting Agent; the runner uses the bound caller instead" },
"request_id": { "$ref": "../../06-data-modeling/_common.schema.json#/$defs/requestId", "description": "Idempotency key of the report (CF104)" }
```

NEW, in the `else` branch, `response` success `data.properties`:

```
"recorded": { "type": "integer", "minimum": 0 },
"kind": { "const": "guard.alert" },
"ids": { "type": "array", "items": { "$ref": "../../06-data-modeling/_common.schema.json#/$defs/uuid7" } }
```

### 4.9 `ARCHITECTURE-SPINE.md` AD-23 — the Delivery Manager row

OLD: `| Retro | Delivery Manager | `.ai-aftifacts/implementation-artifacts/epic-*-retro-*.md`, `.ai-aftifacts/specs/*/RETROSPECTIVE.md`, retro keys in `sprint-status.yaml` |`

NEW: `| Retro | Delivery Manager | `.ai-aftifacts/implementation-artifacts/epic-*-retro-*.md`, `.ai-aftifacts/specs/*/RETROSPECTIVE.md`, `.ai-aftifacts/implementation-artifacts/sprint-status.yaml` |`

Reason: the `PreToolUse` hook sees a write to one file, not the keys of its diff, so it cannot allow the
retro keys alone. The DM owns the file's retro section in the MVP, and a wrong key is caught at review.

## 5. Implementation Handoff

- **Scope:** Minor. The User accepts or rejects each section; the lead applies the accepted edits.
- **Success:** the design checks run clean; the Story 1.10 tests stay green.
