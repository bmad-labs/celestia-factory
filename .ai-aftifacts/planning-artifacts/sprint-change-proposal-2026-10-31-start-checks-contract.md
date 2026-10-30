# Sprint Change Proposal — Start checks and work clone contract

- Date: 2026-10-31
- Status: Applied by the lead agent, 2026-10-31 (User authorized auto-apply when not against intent)
- Trigger: Story 1.7 planning (`.ai-aftifacts/implementation-artifacts/spec-1-7-start-checks-before-any-agent-runs.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

Story 1.7 needs contracts that the design package does not hold:

1. **No code for a staging merge conflict.** The AC says a conflict "refuses the start with a plain message". No code fits: `CF503` is `failed` and tells the caller to rebase. `git.md` opens an Escalation for the Delivery Manager, but at start no Delivery Manager runs.
2. **No rule for "a Blueprint part is present".** FR-1 names intent, PRD, architecture, technical design, spec and Holdout Scenarios. No document says which files under the Blueprint path count as each part.
3. **No commands for the work clone.** `git.md` has the Role worktree row only. It does not say how `staging/` follows `staging` HEAD, what HEAD a Role worktree starts on, or how the gate `merge/` worktree is reset before a merge.
4. **`ClaudeCliApi.version()` has no pin.** The binary path depends on the pinned version, `~/.celestia/tools/claude/<pin>/claude`, so the call needs the pin. A missing binary has no answer.
5. **Missing interfaces.** The start use case reads the Blueprint and reloads the config; `shared-domain.md` has no repository for either.

## 2. Impact Analysis

- **Epic 1:** Story 1.7 only. Story 1.8 reuses `ClaudeCliApi.binary(pin)` and the Role worktrees.
- **Design:** `error-codes.md`, `03-ingress-api/_api.json` (then re-render), `shared-domain.md`, `04-egress-api/git.md`, `04-egress-api/claude-cli.md`, `configuration.md`, `modules.md`.
- **PRD and spine:** no change. FR-1, AD-7, AD-8 and AD-22 are built as written.
- **Intent:** no change. The proposal adds one code and contract detail; it removes no requirement.
- **Code:** built as if applied; `test_error_codes.py` fails until 4.1 is applied.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/01-project-structure/error-codes.md` — new row after CF608

```
| refused | CF609 | `STAGING_CONFLICT` | `main` does not merge into `staging` without a conflict; the message names the files; merge `main` into `staging` by hand, push `staging`, and start again | `start` |
```

### 4.2 `designs/03-ingress-api/_api.json` — `control.start`

`errors`: OLD `["CF101", "Input does not match the schema"]` NEW `["CF101", "Input does not match the schema, or blueprint_path is not an absolute folder"]`. Add after `CF605`: `["CF609", "main does not merge into staging; the merge is aborted"]`. Then run `python3 tools/render_api.py`.

### 4.3 `designs/01-project-structure/shared-domain.md`

Pure rules, new row after `bind_caller`:

```
| `blueprint_parts` | file paths under the Blueprint folder → required parts missing (`CF604`), optional parts missing (one warning). A part is present when one path matches one glob: intent `intent/**`; PRD `prds/**`; architecture `architecture/**`; technical design `design/**` or `architecture/**/designs/**`; spec `**/SPEC.md` (optional); Holdout Scenarios `holdouts/**` (optional) | FR-1, AD-9 |
```

Repository interfaces, new rows after `RejectedChangeRepository`:

```
| `BlueprintRepository` | `FileBlueprintRepository` | `files(blueprint) -> list[str] \| None`: every file below the folder, relative with `/`; None when it is not a folder. Names only; never writes |
| `ConfigRepository` | `TomlConfigRepository` (`shared/config/`) | `load() -> Config`: reads every config file again; `CF604` empty required setting, `CF608` any other problem |
```

`GitApi` row: after `worktree_add(path, worktree, branch, start)` add `worktree_add_detached(path, worktree, ref)`, `reset_hard(path, ref)`, `merge(path, ref, author) -> list[str]` (conflicting paths after an abort; empty when merged).

`ClaudeCliApi` row: OLD `version() -> str` NEW `binary(pin) -> str` (`~/.celestia/tools/claude/<pin>/claude`), `version(pin) -> str \| None` (first word of `--version`; None when missing, failed or past 10 s).

### 4.4 `designs/04-egress-api/git.md` — Commands

OLD:
```
| Sync staging | `git merge --no-edit origin/main` on `staging`, then push | gate `merge/` | `SyncStagingCommand` handler | exit code; conflict files | AD-7, AD-19 |
```
NEW:
```
| Sync staging | gate clone if absent; `git fetch --prune origin`; `merge/` on a detached HEAD: `git worktree add --detach <gate>/merge <base>` or `git reset --hard <base>`, `<base>` = `origin/staging`, else `origin/main` (creates `staging`); `git merge --no-edit origin/main` as the App bot; on a conflict `git diff --name-only --diff-filter=U`, `git merge --abort`; `push origin HEAD:refs/heads/staging` when `HEAD` ≠ `origin/staging` | gate `merge/` | `SyncStagingCommand` handler | exit code; conflict files | AD-7, AD-19 |
| Work clone | `git clone --no-checkout <url> <work>` when absent; `git fetch --prune origin`; `git worktree prune` | `~/.celestia/<repo>/` | `StartFactoryUseCase` | exit code | AD-8 |
| Staging worktree | `git worktree add --detach <work>/staging origin/staging`, or `git reset --hard origin/staging` when it exists | work clone | `StartFactoryUseCase` | exit code | AD-8 |
```

OLD:
```
| Role worktree | `git worktree add <work>/<role> <branch>` | work clone | `StartFactoryUseCase` | exit code | AD-8 |
```
NEW:
```
| Role worktree | `git worktree add --detach <work>/<role> origin/staging`, only when absent; the Agent makes its own `plan/`, `blueprint/`, `proposal/` or `retro/` branch there | work clone | `StartFactoryUseCase` | exit code | AD-8 |
```

Answer handling, OLD:
```
| merge conflict on Sync staging | `main` and `staging` disagree | Aborts the merge; opens an Escalation for the DM to route (Blueprint change against built code) |
```
NEW:
```
| merge conflict on Sync staging | `main` and `staging` disagree | Aborts the merge. At start: refuses with `CF609` naming the files. Later: opens an Escalation for the DM to route (Blueprint change against built code) |
```

### 4.5 `designs/04-egress-api/claude-cli.md` — Other calls

OLD: `| Version check | `<claude> --version` | `StartFactoryUseCase`, before every launch | must equal the pin (`CF605`) |`
NEW: `| Version check | `~/.celestia/tools/claude/<pin>/claude --version`, 10 s timeout | `StartFactoryUseCase`, before every launch | first word must equal the pin; a missing binary, a failure or a timeout also gives `CF605` |`

### 4.6 `designs/01-project-structure/configuration.md` — tuned values, after "git command timeout"

```
| `claude --version` timeout | 10 s | `[ASSUMPTION]`: the first run after an install can wait for the macOS Gatekeeper scan; a timeout gives `CF605` |
```

### 4.7 `designs/01-project-structure/modules.md` — `StartFactoryUseCase`

OLD: `Validates config (`CF604`, `CF608`), the Claude Code pin`
NEW: `Validates the Blueprint parts (`blueprint_parts`; `CF101`, `CF604`, one warning), config (`CF604`, `CF608`), the Claude Code pin`

OLD: `runs `SyncStagingCommand`; sends`
NEW: `runs `SyncStagingCommand` (`CF609`); prepares the work clone, its `staging/` and Role worktrees; sends`

### 4.8 `epics.md` — Story 1.7

OLD: `on a conflict it aborts the merge and refuses the start with a plain message`
NEW: `on a conflict it aborts the merge and refuses the start with `CF609` and a plain message`

### 4.9 Architecture `.memlog.md`

One decision line: CF609, Blueprint part globs, detached work and merge worktrees, `ClaudeCliApi.version(pin)`.

## 5. Implementation Handoff

- **Scope:** Minor. The lead applies the edits above. Story 1.7 code already follows them.
- **Success:** `test_error_codes.py` passes with the CF609 row; `render_api.py` and the design checks of `tools/README.md` run clean.

## Addendum — after review (2026-10-31)

Review of the Story 1.7 code found more gaps. Each change below is built in the code.

1. `CF604` now has two meanings at start: an empty required setting, and a missing Blueprint part (and `origin` with no `main`). The message says so.
2. `control.start` runs git before it answers; the CLI's 30 s answer wait is too short. `celestia start` gets its own wait.
3. The work clone is cloned from the gate clone, so a first start fetches the product repo from GitHub once, not twice.
4. Sync staging: `origin` with no `main` is refused with `CF604`; a push rejected by a race is merged and pushed once more, then `CF503`.
5. `staging/` is read-only on disk: its files lose their write bits after each checkout.

### A.1 `designs/01-project-structure/error-codes.md` — CF604

OLD:
```
| refused | CF604 | `CONFIG_MISSING` | A required setting is empty; the message names it | `start` |
```
NEW:
```
| refused | CF604 | `CONFIG_MISSING` | A required setting or Blueprint part is missing; the message names it | `start` |
```

Same message in `runtime/celestia/utils/error_codes.py`.

### A.2 `designs/01-project-structure/configuration.md` — tuned values, after "`claude --version` timeout"

```
| `celestia start` answer wait | 12 min (6 × git command timeout) | `control.start` runs at most six network git calls before it answers (gate clone, gate fetch, `staging` push, one fetch and push again after a rejected push, work fetch), each ended by the 120 s git timeout; local git commands take seconds. Other commands keep the 30 s answer wait |
```

### A.3 `designs/04-egress-api/git.md` — Commands

OLD:
```
| Sync staging | gate clone if absent; `git fetch --prune origin`; `merge/` on a detached HEAD: `git worktree add --detach <gate>/merge <base>` or `git reset --hard <base>`, `<base>` = `origin/staging`, else `origin/main` (creates `staging`); `git merge --no-edit origin/main` as the App bot; on a conflict `git diff --name-only --diff-filter=U`, `git merge --abort`; `push origin HEAD:refs/heads/staging` when `HEAD` ≠ `origin/staging` | gate `merge/` | `SyncStagingCommand` handler | exit code; conflict files | AD-7, AD-19 |
| Work clone | `git clone --no-checkout <url> <work>` when absent; `git fetch --prune origin`; `git worktree prune` | `~/.celestia/<repo>/` | `StartFactoryUseCase` | exit code | AD-8 |
| Staging worktree | `git worktree add --detach <work>/staging origin/staging`, or `git reset --hard origin/staging` when it exists | work clone | `StartFactoryUseCase` | exit code | AD-8 |
```
NEW:
```
| Sync staging | gate clone if absent; `git fetch --prune origin`; no `origin/main`: `CF604`; `merge/` on a detached HEAD: `git worktree add --detach <gate>/merge <base>` or `git reset --hard <base>`, `<base>` = `origin/staging`, else `origin/main` (creates `staging`); `git merge --no-edit origin/main` as the App bot; on a conflict `git diff --name-only --diff-filter=U`, `git merge --abort`; `push origin HEAD:refs/heads/staging` when `HEAD` ≠ `origin/staging`; a rejected push: fetch, reset, merge and push once more, then `CF503` | gate `merge/` | `SyncStagingCommand` handler | exit code; conflict files | AD-7, AD-19 |
| Work clone | `git clone --quiet --no-checkout <gate> <work>`, then `git remote set-url origin <url>`, when absent (objects from the local gate, which the sync just fetched); `git fetch --prune origin`; `git worktree prune` | `~/.celestia/<repo>/` | `StartFactoryUseCase` | exit code | AD-8 |
| Staging worktree | `git worktree add --detach <work>/staging origin/staging`, or, when it exists, give its files owner write, then `git reset --hard origin/staging`; then clear the write bits of every file (folders keep theirs) | work clone | `StartFactoryUseCase` | exit code | AD-8 |
```

### A.4 `designs/01-project-structure/shared-domain.md` — API interfaces

`GitApi` row: after `clone(url, path, token)` add `clone_local(source, path, url)`.

New row after `LaunchdApi`:
```
| `FilePermissionsApi` | `PosixFilePermissionsApi` | `set_read_only(folder, read_only)`: clears the write bits of every file below the folder, or gives the owner write back; folders keep theirs; symbolic links skipped — the read-only `staging/` worktree (AD-8) |
```

`BlueprintRepository` row: OLD `Names only; never writes` NEW `Names only; skips hidden entries and `node_modules/`; never writes`.

### A.5 Architecture `.memlog.md`

One decision line for this addendum.
