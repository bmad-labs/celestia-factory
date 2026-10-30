# Sprint Change Proposal — Session launch contract

- Date: 2026-10-31
- Status: Applied by the lead agent, 2026-10-31 (User authorized auto-apply when not against intent)
- Trigger: Story 1.8 planning (`.ai-aftifacts/implementation-artifacts/spec-1-8-launch-agent-sessions-in-tmux-with-their-profiles.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

Story 1.8 needs contract detail that the design package does not hold, or holds in a form that cannot work:

1. **Rendered settings cannot live in the locked deploy.** The AC says `--settings <runtime>/settings/<role>.json`. Each file holds a per-launch `FACTORY_SETTINGS_MARKER`, and the locked deploy (Story 1.17) is read-only. Lab Agents share a Role but need their own marker and `FACTORY_AGENT_ID`. So the runner renders one file per Agent at each launch, outside the deploy.
2. **`control.start` errors miss the launch refusals.** `control.start` now launches the shared Agents, so `CF602` and `CF603` can reach the User. `_api.json` does not list them.
3. **tmux window command gives no pid.** Caller binding needs the `claude` pid. `new-window` must print the window id and pane pid, and `factory-exec` must replace itself with `claude` so the pane pid is the `claude` pid.
4. **Interfaces.** `shared-domain.md` has `launch_argv(profile, session)`, `agents()`, `new_window(name, argv, env)`. The binary depends on the pin; the window needs a cwd and returns ids; the login env, the session lock probe, the Factory Claude config and the settings files have no interface.
5. **Two fixed timeouts are not in the timings table**: `claude agents --json` 2 s and `$SHELL -lic env` 10 s.

## 2. Impact Analysis

- **Epic 1:** Story 1.8 AC text (4.1). Story 1.17 renders from the locked deploy into the same `settings/` folder.
- **Design:** `04-egress-api/claude-cli.md`, `04-egress-api/tmux.md`, `04-egress-api/macos-host.md`, `05-claude-code-integration/README.md`, `01-project-structure/shared-domain.md`, `01-project-structure/configuration.md`, `03-ingress-api/_api.json` (then re-render).
- **PRD and spine:** no change. AD-1, AD-2, AD-15 and AD-17 are built as written.
- **Intent:** no change. The proposal moves one file location and adds contract detail; it removes no requirement.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `epics.md` — Story 1.8

OLD: `--settings <runtime>/settings/<role>.json`
NEW: `--settings ~/.celestia/<repo>/settings/<agent-id>.json`

OLD: `**And** its `--settings` file is rendered per Role with`
NEW: `**And** its `--settings` file is rendered per launch from the Role template in `<runtime>/settings/<role>.json` with`

### 4.2 `04-egress-api/claude-cli.md` — Launch and resume

OLD: `factory-exec <session-id> -- \`
NEW: `<python> <runtime>/celestia/apps/factory_exec.py <session-id> -- \`

OLD: `  --settings <runtime>/settings/<role>.json \`
NEW: `  --settings ~/.celestia/<repo>/settings/<agent-id>.json \`

OLD row: `| `--settings` | locked deploy, per Role (...) | pins hooks, permissions, marker, status line |`
NEW row: `| `--settings` | rendered at each launch from the Role template into `~/.celestia/<repo>/settings/<agent-id>.json`, mode `0600` | pins hooks, permissions, marker, status line; a broken pin refuses with `CF608` |`

Add after the table:

```
`factory_exec.py` holds `flock` on `registry/locks/<session-id>.lock` (home from `FACTORY_HOME`), keeps the descriptor
across `os.execv`, and replaces itself with `claude`, so the tmux pane pid is the `claude` pid. A held lock: exit 3.
Before a launch the runner refuses with `CF602` when the lock is held or `claude agents --json` lists a live process
(an entry with `pid`) with that `sessionId`, and with `CF603` when a live entry has the display name as `name` and
another `sessionId`. `claude agents --json` failing or passing 2 s refuses the launch (`CF999`). The call runs with
`CLAUDE_CONFIG_DIR` = the Factory config folder. Until Story 1.17, `runtime_sha` is `origin/main` of `work/`.
```

### 4.3 `04-egress-api/tmux.md` — New Agent window row

OLD: `tmux -L celestia new-window -d -t factory -n <display name> -c <cwd> -e KEY=VALUE … <launch argv>` … `| window id |`
NEW: `tmux -L celestia new-window -d -P -F '#{window_id} #{pane_pid}' -t factory: -n <display name> -c <cwd> -e KEY=VALUE … <launch argv>` … `| window id, pane pid (= claude pid) |`

Add: `The tmux binary is looked up on the User's login PATH; launchd gives the runner a bare one. A start runs has-session -t factory first and makes the session only when it fails.`

### 4.4 `04-egress-api/macos-host.md` — Login environment

Add: `Command: $SHELL -lic "printf '\0celestia-env\0'; env -0" ($SHELL unset: /bin/zsh); the env is read after the mark, so text from profile scripts is skipped. Dropped names: any matching TOKEN|SECRET|PASSW|PASSPHRASE|CREDENTIAL|PRIVATE|API_?KEY|ACCESS_?KEY|AUTH (any case), and PWD, OLDPWD, SHLVL, _, TMUX, TMUX_PANE. A failure or timeout gives the runner's own env for that launch, with a warning; the next launch tries again.`

### 4.5 `05-claude-code-integration/README.md` — `--settings` per Role

OLD: `The runner renders one file per Role from `.factory-runtime/settings/` into the locked deploy.`
NEW: `The runner renders one file per Agent at each launch, from the Role template in `.factory-runtime/settings/<role>.json` (placeholders `{{home}}`, `{{marker}}`), into `~/.celestia/<repo>/settings/<agent-id>.json`, mode `0600`.`

### 4.6 `01-project-structure/shared-domain.md` — API and repository interfaces

OLD: `launch_argv(profile, session) -> list[str]`, `agents() -> list[AgentStatus]`
NEW: `launch_argv(pin, launch: SessionLaunch) -> list[str]`, `agents(pin) -> list[AgentStatus]` (`CF999` when it fails)

OLD: `new_window(name, argv, env)`
NEW: `ensure_session()`, `new_window(name, cwd, env, argv) -> TmuxWindow` (window id, pane pid)

New API rows:
```
| `LoginEnvApi` | `LoginShellEnvApi` | `environment() -> dict` (`$SHELL -lic`, captured once; runner env on failure) |
| `SessionLockApi` | `FlockSessionLockApi` | `is_held(session_id) -> bool` (probes the `factory-exec` lock) |
```
New repository rows: `ClaudeConfigRepository` (`trust(folder)`, `link_user_skills()`), `SettingsRepository` (`template(role)`, `write(agent_id, settings) -> path`). `RegistryRepository` gains `save(session)`.

### 4.7 `01-project-structure/configuration.md` — Fixed timings

Add rows:
```
| `claude agents --json` timeout | 2 s | R28: it answers in about 0.19 s; a launch refuses when it fails |
| Login env capture timeout | 10 s | `[ASSUMPTION]`: profile scripts of an interactive login shell |
```

### 4.8 `03-ingress-api/_api.json` — `control.start` errors

Add after `CF609`: `["CF602", "A live process already holds the session id of a shared Agent"]`, `["CF603", "Another live session uses the display name of a shared Agent"]`. Then run `python3 tools/render_api.py`.

## 5. Implementation Handoff

- **Scope:** Minor. The lead applies the edits above.
- **Success:** `render_api.py` and the design checks run clean; Story 1.8 tests stay green.

## 6. Addendum after review

- Trigger: lead review of the Story 1.8 code, 2026-10-31.
- Changes: the session env goes in a `0600` file that `factory-exec` reads and deletes, not on the tmux command line (visible in `ps`); terminal names are dropped from the passed env; the runner kills a window whose launch failed after it opened; a resume needs the transcript file, a held lock counts as live, a partial start names the running Agents; the start writes the `bin/celestia` shim and pre-trusts the five folders in one write; settings templates render `FACTORY_AGENT_ID` and `FACTORY_ROLE`; the tmux timeout is a fixed timing and the `celestia start` wait adds the launch budget; a failed login-env capture is kept for the runner's life.
- Intent: no change. Each edit adds safety or contract detail; none removes a requirement.

### `designs/04-egress-api/claude-cli.md`

OLD:
```
<python> <runtime>/celestia/apps/factory_exec.py <session-id> -- \
```
NEW:
```
<python> <runtime>/celestia/apps/factory_exec.py <session-id> <env-file> -- \
```

### `designs/04-egress-api/claude-cli.md`

OLD:
```
`factory_exec.py` holds `flock` on `registry/locks/<session-id>.lock` (home from `FACTORY_HOME`), keeps the descriptor
across `os.execv`, and replaces itself with `claude`, so the tmux pane pid is the `claude` pid. A held lock: exit 3.
```
NEW:
```
`factory_exec.py` reads and deletes `<env-file>` (`registry/env/<session-id>.env`, a JSON object, mode `0600`, so no
env value shows in `ps`), holds `flock` on `registry/locks/<session-id>.lock` (home from the file's `FACTORY_HOME`),
keeps the descriptor across `os.execve`, and replaces itself with `claude` under the window's env with the file's laid
over it, so the tmux pane pid is the `claude` pid. A held lock: exit 3; a bad file or a command that cannot run: exit 2.
```

### `designs/04-egress-api/claude-cli.md`

OLD:
```
`CLAUDE_CONFIG_DIR` = the Factory config folder. Until Story 1.17, `runtime_sha` is `origin/main` of `work/`.
```
NEW:
```
`CLAUDE_CONFIG_DIR` = the Factory config folder. Until Story 1.17, `runtime_sha` is `origin/main` of `work/`; it is
read before the window opens. When the registry save or the `session.started` append fails after the window opened,
the runner kills that window and passes the error on. At start, a registered session counts as live when `claude agents`
lists it or its lock is held; a registered session that is not live is resumed only when its transcript file exists,
else a new session starts. A start refusal after some launches names the Agents already running. The start pre-trusts
the five shared folders in one write of `.claude.json`; a file that does not parse twice in a row, or is not an
object, refuses with `CF999` naming it.
```

### `designs/04-egress-api/tmux.md`

OLD:
```
-c <cwd> -e KEY=VALUE … <launch argv>` | `LaunchSessionCommand` | window id, pane pid (= claude pid) |
```
NEW:
```
-c <cwd> <launch argv>` | `LaunchSessionCommand` | window id, pane pid (= claude pid); other output: `CF999` |
```

### `designs/04-egress-api/tmux.md`

OLD:
```
| Stop window | `tmux -L celestia kill-window -t <window>` after the session ended | `StopSessionCommand` | exit code |
```
NEW:
```
| Stop window | `tmux -L celestia kill-window -t <window>` after the session ended, or after a launch that failed once its window opened | `StopSessionCommand`, `LaunchSessionCommand` | exit code |
```

### `designs/04-egress-api/tmux.md`

OLD:
```
The tmux binary is looked up on the User's login PATH; launchd gives the runner a bare one.
```
NEW:
```
The tmux binary is looked up once on the User's login PATH; launchd gives the runner a bare one. Every tmux call has a 10 s timeout.
```

### `designs/04-egress-api/macos-host.md`

OLD:
```
and PWD, OLDPWD, SHLVL, _, TMUX, TMUX_PANE. A failure or timeout gives the runner's own env for that launch, with a warning; the next launch tries again.
```
NEW:
```
and PWD, OLDPWD, SHLVL, _, TMUX, TMUX_PANE, TERM, TERM_PROGRAM, TERM_PROGRAM_VERSION, COLORTERM (the Agent window sets its own). A failure or timeout gives the runner's own env, with a warning, kept for the runner's life.
```

### `designs/05-claude-code-integration/README.md`

OLD:
```
(placeholders `{{home}}`, `{{marker}}`)
```
NEW:
```
(placeholders `{{home}}`, `{{marker}}`, `{{agent_id}}`, `{{role}}`)
```

### `designs/01-project-structure/shared-domain.md`

OLD:
```
| `ClaudeConfigRepository` | `FileClaudeConfigRepository` | `trust(folder)`, `link_user_skills()` |
```
NEW:
```
| `ClaudeConfigRepository` | `FileClaudeConfigRepository` | `trust(folders)` (one write), `link_user_skills()`, `has_transcript(folder, session_id)` |
| `SessionEnvRepository` | `FileSessionEnvRepository` | `write(session_id, env) -> path` (`registry/env/<session-id>.env`, `0600`) |
| `CliShimRepository` | `FileCliShimRepository` | `install()` (`bin/celestia`, `0755`, runs the CLI app with the absolute `uv`) |
```

### `designs/01-project-structure/shared-domain.md`

OLD:
```
`new_window(name, cwd, env, argv) -> TmuxWindow` (window id, pane pid)
```
NEW:
```
`new_window(name, cwd, argv) -> TmuxWindow` (window id, pane pid), `kill_window(window)`
```

### `designs/01-project-structure/configuration.md`

OLD:
```
| `celestia start` answer wait | 12 min (6 × git command timeout) | `control.start` runs at most six network git calls before it answers (gate clone, gate fetch, `staging` push, one fetch and push again after a rejected push, work fetch), each ended by the 120 s git timeout; local git commands take seconds. Other commands keep the 30 s answer wait |
```
NEW:
```
| tmux command timeout | 10 s | `[ASSUMPTION]`: tmux answers in milliseconds; this only guards against a hung server |
| `celestia start` answer wait | 14 min 52 s (6 × git command timeout + login env + 6 × `claude agents` + 15 × tmux) | `control.start` runs at most six network git calls before it answers (gate clone, gate fetch, `staging` push, one fetch and push again after a rejected push, work fetch), each ended by the 120 s git timeout; local git commands take seconds. Then it launches the five shared Agents: the login env once (10 s), its own `claude agents` call, and per Agent one `claude agents` call (2 s) and at most three tmux calls (10 s each). Other commands keep the 30 s answer wait |
```

### `designs/01-project-structure/configuration.md`

OLD:
```
Set by the runner's launch function, the same on start and resume (AD-1).
```
NEW:
```
Set by the runner's launch function, the same on start and resume (AD-1). The runner writes them to `registry/env/<session-id>.env` (mode `0600`); `factory-exec` reads and deletes that file, so no value shows in `ps`.
```

### `designs/01-project-structure/configuration.md`

OLD:
```
| `PATH` prefix | path | `~/.celestia/<repo>/bin` | Holds the `celestia` shim (and the `gh` read wrapper, D12) ahead of the User's tools |
```
NEW:
```
| `PATH` prefix | path | `~/.celestia/<repo>/bin` | Holds the `celestia` shim, written at each start (`exec <absolute uv> run --no-project <runtime>/celestia/apps/cli_app.py "$@"`), and the `gh` read wrapper (D12), ahead of the User's tools |
```

### `designs/01-project-structure/README.md`

OLD:
```
sessions.json, locks/, doorbell/,
```
NEW:
```
sessions.json, locks/, env/, doorbell/,
```
