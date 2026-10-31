# Epic 1 Context: Start, watch and control the Factory

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the Factory's base from an empty repo. The User installs the Factory into a product repo, starts it from Claude Code, and watches each Agent as a tab in iTerm2. The User can pause, resume, stop, hold one Agent and ask status in plain words. A background runner under launchd keeps the Factory going with the chat closed, after a crash, after a closed tab and after the Mac sleeps. Guards (Protected Files, settings pins, fail-closed hooks) and the daily budget and plan-limit guards are on from day one. Every later Epic builds on this runner, socket, record store, session launcher and hook app.

## Stories

- Story 1.1: Repo scaffold and tool check
- Story 1.2: Install the Factory into a product repo
- Story 1.3: Validated Factory settings
- Story 1.4: Blackboard record and snapshot store
- Story 1.5: GitHub App token and the `factory/state` branch
- Story 1.6: Runner, control socket and `celestia` CLI
- Story 1.7: Start checks before any Agent runs
- Story 1.8: Launch Agent sessions in tmux with their Profiles
- Story 1.9: Watch the Factory in iTerm2
- Story 1.10: Guards that keep Agents inside their lane
- Story 1.11: Keep sessions alive through crashes and closed tabs
- Story 1.12: Wake an Agent when work waits
- Story 1.13: Survive sleep and stay awake on its own
- Story 1.14: Pause, resume, hold and stop
- Story 1.15: Cost meter and budget guard
- Story 1.16: Status in plain words
- Story 1.17: Locked runtime deploy and Profile restart limits
- Story 1.18: Claude Code pin and smoke test

## Requirements & Constraints

- **Start refuses when not ready.** Missing intent, PRD, architecture or technical design under the Blueprint path: refuse, name the missing parts in plain words. Missing spec or Holdout Scenarios: warn once, continue. Empty required setting: `CF604`. Claude Code version drift: `CF605`. Failed smoke test on a new version: `CF606`. A `main` → `staging` merge conflict: `CF609`.
- **Required `factory.toml` keys:** `budget_usd_per_day`, `user_priorities_path`, `user_github_login`, `github_app_id`, `github_installation_id`, `board_project_number`; empty = missing or `""`, whatever the type (`CF604`). Stack settings (`app_start_command`, `quality.toml` commands) come from the installer's stack preset (`node`, `python`, `go`, `other`); `""` = not set, which never refuses the start and makes a setup Story (D28). `allow_main_merge` / `allow_production_deploy` = `true` is refused as post-MVP.
- **Per-Role Profiles** set model, effort, `autocompact_window`, active-compaction keys and restart limits (`max_compactions`, `max_rss_mb`, `max_age_hours`). A running session keeps its Profile; a change applies at its next restart.
- **Fixed ids vs display names.** Stored data uses fixed ids only: `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director`, `lab-<n>-dev`, `lab-<n>-validator`. The active Term Set (`teyvat` default, `enterprise`) gives display names.
- **Recoverability.** All state lives in files and GitHub. Resume continues from the last recorded state, with no record lost or written twice. Nothing is deleted: logs roll to `archive/`, rejected changes go to `archive/rejected/`.
- **Safety.** No Agent writes `main`, secrets or Protected Files. MVP enforcement is tool permissions and hooks only (no OS sandbox, no GitHub rulesets). Agents act on GitHub only as the Factory App, never as the User.
- **Write matrix (AD-23).** The guard file `.claude/settings*.json` is denied to every Role, whatever its row says: a live session runs an edited `--settings` file at once (AD-9). The Operations Director's Proposal row keeps `.factory-runtime/**`, `.claude/**`, `_bmad/custom/**` and `.github/workflows/**`. The Delivery Manager's Retro row covers the whole `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, not its retro keys alone: the hook sees a file, not the keys of its diff, so review catches a wrong key. `gh api` writes are found by `-X` / `--method` only; a `-f` or `--input` write stays an accepted hole, as AD-10 accepts for holdouts.
- **Cost.** 90 % of today's budget or of a 5-hour / 7-day plan limit refuses new claims (`CF408`, `CF409`). 100 % of budget: running steps finish, then wait. A `rate_limit` stop failure pauses until the earliest reset; never treated as a crash.
- **Installer** checks `uv` ≥ 0.11, `tmux` ≥ 3.6b, `git`, `gh` ≥ 2.103, `claude`. It prints the `brew install` line for a missing or too-old tool, never installs it, and fails with `CF607`. A re-install updates Factory code and never overwrites the User's config files or keys in `.claude/settings.json`.
- **CLI output:** plain summary by default, response object with `--json`. Exit codes: 0 ok, 2 invalid, 3 refused, 1 failed. Runner down: every command but `start` prints "the Factory runner is not running" (`CF601`), exit 1.
- **Status** fits in under three short lines: running or paused, each Agent's state (working, idle, blocked, held), budget % and active guard, open health problems, and whether a question waits for the User. Name an Agent blocked on a permission prompt.

## Technical Decisions

**Stack.** Python 3.14 run with `uv run --no-project <runtime>/celestia/apps/<app>.py`, third-party deps declared inline (PEP 723). Node 26 for the installer only. Claude Code pinned at 2.1.308, Factory-owned install at `~/.celestia/tools/claude/<version>/claude`, updates off (`DISABLE_UPDATES=1`, `DISABLE_AUTOUPDATER=1`). Never use the User's `claude`.

**Source tree (`celestia-factory` repo).**

```
package.json, installer/                 # npx celestia-factory install
runtime/                                 # → <product>/.factory-runtime/ (with VERSION)
  celestia/
    modules/<module>/{usecases,commands/handlers,events/handlers,models/{requests,responses,presenters}}
      <module>_controller.py, <module>_module.py
    shared/{domain/{entities,types,rules,repositories,apis,enums,constants},
            common/{models/seedwork,utils},bus,config,files/repositories,api/impl,
            transports/{rpc,timers,hooks,cli},logger}
    utils/                               # response.py, error_codes.py
    apps/{runner_app,hook_app,statusline_app,cli_app}.py
  settings/  sandbox/ (empty in MVP)  config/{factory.toml,quality.toml,profiles/,term-sets/}
skills/{factory,factory-<role>}/         # → .claude/skills/
bmad-custom/                             # → _bmad/custom/
workflows/                               # → .github/workflows/
tests/{e2e,smoke}/
```

The CLI app is `apps/cli_app.py`. Ignore the older `runner/cli.py` mention in the design canon.

**Layers and dependency rules (D18: Clean Architecture + Modular, plain Python).**
1. `shared/domain/` imports the standard library only. No subprocess, no HTTP, no file I/O. A test must fail on any other import.
2. A use case depends only on domain entities, repository and API interfaces, and the command bus.
3. Commands sit at the use-case layer and carry cross-module calls. The handling module owns the command.
4. A controller depends on use cases only. One controller per module holds every entry (JSON-RPC method, timer, hook event, status line).
5. Only `shared/transports/` and `shared/api/impl/` import third-party code. Each `apps/*.py` is the composition root: it builds implementations and passes them to constructors. No DI framework.
- Each package `__init__.py` exports one list: `USE_CASES`, `COMMAND_HANDLERS`, `EVENT_HANDLERS`. File names: `{action}_usecase.py`, `{action}_command.py`, `{action}_handler.py`, `{name}_presenter.py`.
- A state-changing use case returns a `…Response`; a read or command-backed use case returns a `…Presenter`. Never a raw entity.
- Epic 1 modules: `control`, `sessions`, `clocks` (re-wake), `metering`, `publishing` (state commit, token), `observing` (`hook.alert`, spool drain) in the runner; `guarding` in the hook app; `metering` status-line entry in the status-line app. The CLI holds no use case.
- Outside calls go through `shared/domain/apis/` interfaces (`ClaudeCliApi`, `TmuxApi`, `GitApi`, `GitHubApi`, `KeychainApi`, `PowerApi`, `ProcessTreeApi`, `MessagingApi`, `DoorbellApi`, `RunnerApi`, `SpoolApi` (`append(report)`, `drain() -> list[dict]`, implemented by `SpoolFileApi`), `ItermApi`, `ClockApi`); fake them in unit tests.

**Response shape and error codes (`utils/`).** Success `{status: "ok", code: "CF000", message, data}`. Failure `{status: invalid|refused|failed, code, message}`, no `data`. `utils/` holds every code:
- CF000 `OK`
- CF101 `INPUT_INVALID`, CF102 `RECORD_UNKNOWN`, CF103 `HOLDOUT_PATH_REFUSED`, CF104 `REQUEST_ID_REUSED`
- CF201 `ROLE_NOT_ALLOWED`, CF202 `PROTECTED_PATH`, CF203 `HOLDOUT_READ_DENIED`, CF204 `GH_WRITE_DENIED`, CF205 `NOT_CHANNEL_MEMBER`, CF206 `BRANCH_NOT_OWN`, CF207 `SESSION_NOT_FACTORY`
- CF301 `LOCK_TIMEOUT`, CF302 `STATE_MOVE_INVALID`, CF303 `NOT_OWNER`, CF304 `REVIEW_NOT_READY`
- CF401–CF411: `GRADE_BLOCKS_MERGE`, `STALE_BASE`, `SHA_NOT_GRADED`, `DONE_DIFF_INVALID`, `LAB_BUSY`, `LAB_LIMIT`, `LAB_NAME_USED`, `BUDGET_LIMIT` (408), `PLAN_LIMIT` (409), `PAUSED` (410), `UNKNOWN_STORY` (411)
- CF501 `GITHUB_UNAVAILABLE`, CF502 `GITHUB_REJECTED`, CF503 `PUSH_REJECTED`
- CF601 `RUNNER_UNAVAILABLE`, CF602 `SESSION_RUNNING`, CF603 `NAME_TAKEN`, CF604 `CONFIG_MISSING`, CF605 `CLAUDE_VERSION_MISMATCH`, CF606 `SMOKE_TEST_FAILED`, CF607 `TOOL_CHECK_FAILED` (refused, exit 3), CF608 `CONFIG_INVALID`, CF609 `STAGING_CONFLICT`
- CF999 `UNKNOWN`

Messages and statuses are in `designs/01-project-structure/error-codes.md`.

**Fixed timings and caps (`shared/domain/constants/`).** Runner tick 5 s; loop 60 s; final-save timeout 180 s; SIGTERM → SIGKILL grace 10 s; sleep gap 60 s; `send-keys` quiet time 5 min; wake proof window 10 s; status-line refresh 30 s; meter reading stale after 5 min; app token renewal 55 min (JWT lives 9 min); transcript keep 30 days; inbox re-wake = unacked item older than one tick; launch crash window 10 s (retry once); log rollover 5 MB; CLI socket wait on start 10 s and the start answer wait 14 min 52 s; socket connect 1 s / answer 30 s; hook limit 5 s (`SessionStart` 10 s), runner call from a hook 1 s connect / 2 s answer (`HOOK_ANSWER_TIMEOUT`); iTerm2 view session wait 10 s, poll 0.25 s, `osascript` timeout 60 s; git command 120 s; `gh` command 30 s, at most one write per second; `claude agents --json` timeout 2 s; `$SHELL -lic env` 10 s; record and spool lock wait 1 s. Also the later-Epic caps: help step 5 min, Escalation deadline 24 h, 10 exchanges, 5 Review Cycles, 3 Lab loops, health digest 15 min, 2 parked Stories per Lab, Lab ports `4000 + 100·n`.

**Runner and socket.** One process per repo under launchd (`dev.celestia.<repo>.runner`, `KeepAlive`, `RunAtLoad`, logs in `~/.celestia/<repo>/logs/`). Spends no tokens, runs no product code. JSON-RPC 2.0 on `~/.celestia/<repo>/registry/runner.sock` (mode `0600`), one JSON object per line, one request per connection. Every Factory outcome travels in `result`; `error` only for protocol faults (`-32700`, `-32600`, `-32601`). Methods: 6 `control.*`, 6 `hook.*`, 31 `agent.*`. Caller binding: `LOCAL_PEERPID` → walk parents to the nearest registered `claude` pid → fixed id and Role. No command takes an identity; `FACTORY_AGENT_ID` / `FACTORY_ROLE` are for display only. `control.*` only from outside any session; a session calling it gets `CF201`, and a caller that binds to no session gets `CF207`. `<repo>` = `<owner>-<name>` of the GitHub remote.

**Record and snapshot store.** Records: JSONL envelope `id` (UUIDv7), `time` (ISO-8601 UTC), `agent`, `kind`, `request_id`, then kind fields; schema-checked before append. Append = `O_APPEND` + `flock` + one line + `fsync`. Same `request_id` and same fields: return the first record; different fields: `CF104`. Snapshots (`control.json`, `budget.json`, `contacts.json`, `worktrees.json`): archive old → temp file → `fsync` → rename. The runner is the only writer of `.factory/` and keeps in-memory `request_id` indexes, rebuilt at start. Hooks never write `.factory/`. `.factory/` lives on `factory/state` in the gate clone `~/.celestia/<repo>/gate/state/`; committed and pushed once per loop after a check against the runner's write journal. Commit author `<app-slug>[bot]`, no `Co-authored-by`.

**Runner-only state** outside `.factory/`, never committed: `registry/sessions.json` (session id, pid, window, messaging socket, marker nonce, runtime SHA, status, compaction counts), `registry/locks/`, `registry/env/`, `registry/doorbell/`, `meter/<session_id>.json`, `spool/hooks.jsonl`, `secrets/app-token`.

**GitHub and git.** Token: RS256 JWT signed with the standard library from the keychain key `celestia.<repo>.app-key`, one HTTPS call mints the installation token; key stays in memory only. Other GitHub calls use `gh` with `GH_TOKEN` and the Factory's own `GH_CONFIG_DIR`. git: argv lists only, `-c core.hooksPath=/dev/null -c core.fsmonitor=false`, token per call in an `http.extraheader`, never stored in git config. Non-fast-forward push on `factory/state`: fetch, rebase own commit, push again.

**Session launch (one function for start and resume).** `factory-exec <session-id> <env-file> -- <claude> [--session-id|--resume] <id> --name <display name> --settings <home>/settings/<agent-id>.json --setting-sources project --strict-mcp-config --permission-mode <mode> --model <m> --effort <e> --autocompact <window> "<first prompt>"`. `factory-exec` reads and deletes the env file, holds `flock` on `registry/locks/<session-id>.lock` across `execve`, so the pane pid is the `claude` pid. tmux server `-L celestia`, session `factory`, one window per Agent named by display name. Env: `CLAUDE_CONFIG_DIR=~/.celestia/<repo>/claude/`, `CLAUDE_CODE_RETRY_WATCHDOG=1`, `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0`, `DISABLE_UPDATES=1`, `FACTORY_AGENT_ID`, `FACTORY_ROLE`, `FACTORY_HOME`, `GH_CONFIG_DIR`, `~/.celestia/<repo>/bin` first on `PATH`, plus the User's login env from `$SHELL -lic env` with secret-looking names dropped. Pre-trust key (assumption, checked by smoke test): `projects["<abs cwd>"].hasTrustDialogAccepted = true` in `<CLAUDE_CONFIG_DIR>/.claude.json`. `~/.claude/skills/` linked as `claude/skills/`; no User settings, plugins, hooks, CLAUDE.md or MCP servers. Refusals: `CF602` lock held or live id, `CF603` live display name, `CF608` a rendered file that breaks a pin.

**Pinned in every `--settings` file:** `disableAllHooks: false`; permission mode never `bypassPermissions`; `crossSessionInbound: accept`; `cleanupPeriodDays: 30`; status line `celestia-statusline` with `refreshInterval: 30`; `env.FACTORY_SETTINGS_MARKER` = per-launch nonce; holdout `Read` deny for every Role but the App Validator; shared Agents may read `work/lab-*/**`. Story 1.10 registers `SessionStart` (timeout 10) and `PreToolUse` (timeout 5); the other six events join with the Stories that own them.

**Hooks (`celestia-hook <event>`).** Events: `SessionStart`, `CwdChanged`, `PreToolUse`, `PostToolUse`, `Stop`, `PreCompact`, `StopFailure`, `FileChanged`. Decision = exit 0 with JSON; doorbell = exit 2 with stderr only; never both. Deny hooks fail closed on crash or timeout. Runner down: deny hooks decide from local rules; report hooks append to `spool/hooks.jsonl` under `flock`, drained at the next runner start (one line = `{"method": "hook.alert", "params": {…}}`). `hook.alert` refuses the record with `CF601` while `gate/state/` does not exist, because the append would create `gate/state/.factory/` and a non-empty `gate/` stops the first `git clone` of `PrepareStateUseCase`; the hook spools it instead, and the runner replays the spool only when that worktree exists. A spool from before the first gate clone waits for the next start.

**Guard contract (Story 1.10).** `DrainSpoolUseCase` is the one use case that calls another: it replays each spooled report through `RecordAlertUseCase`, and the runner calls it at start, not on a timer. A `hook.alert` carries `rule`, `agent_id`, `session_id`, `tool`, `target` and the `request_id` the hook minted for that deny; `agent_id` is not trusted, because the runner records the agent and session it bound from the caller's process tree. A replay writes the same `request_id`, so a report that arrives twice is one `guard.alert` (`CF104`), and a report the runner could not record goes back into the spool. The answer `data` is `{recorded, kind, ids}` (`kind` = `guard.alert`, `ids` = the record ids). Pure rules in `shared/domain/rules/`: `protected_path` (`CF202`), `holdout_path` (`CF203`), `gh_write_command` (`CF204`). The hook reads `user_priorities_path` and `factory_wiki_path` from `factory.toml` with `tomllib`, without the schema load: a broken `quality.toml`, Profile or Term Set must not deny every write. A `factory.toml` it cannot read refuses the call (`CF608`).

**Protected paths and the project guard.** Protected globs: `.ai-aftifacts/planning-artifacts/{intent,prds,architecture,design}/**`, `.ai-aftifacts/planning-artifacts/holdouts/**`, the User Priorities path, `.factory-runtime/**`, `.claude/**`, `.mcp.json`, `_bmad/custom/**`, `.github/workflows/**`; `factory_wiki_path` denied to every Agent. The write rights follow the AD-23 rows per Role; `.claude/settings*.json` is denied to every Role because a live session runs an edited guard at once, and that narrowing is the settings files only: `.factory-runtime/**` stays inside the Operations Director's row. Project guard `~/.celestia/bin/celestia-guard session-start` in the product repo's `.claude/settings.json`: allow outside `~/.celestia/*/work/`, end a Factory-worktree session without the marker (`CF207`), allow when the guard binary is missing. It is a transport over the two domain rules `factory_worktree` and `marker_allows`, not a `GuardingController` method: its process has no `FACTORY_HOME`, so it cannot build the Role use cases. `SessionStart` answers nothing at all until Story 1.12: an allowed session prints no JSON, and only the refusal prints `continue: false` with `CF207`; Story 1.12 adds `watchPaths: [<bell>]` to the allowed answer. `StopFailure` / `FileChanged` input field names (`error`, `file_path`) are assumptions until the smoke test logs real inputs.

**Wake.** Exact doorbell: ``[factory-wake id=<id>] New work is waiting. Run `celestia inbox`. Do not reply to this message.`` (`<id>` = `w-<n>` per Agent). Order: messaging socket line `{"type":"user","message":{"role":"user","content":"<line>"}}` → file doorbell `registry/doorbell/<fixed-id>.bell` → gated `send-keys -l` → resume. Stop at the first step that shows `busy` or an ack within 10 s. `send-keys` gate: no human key in 5 min (`client_activity`), `pane_in_mode` = 0, no draft on the prompt line, `hold` off. Status from `claude agents --json` matched by pid: `waiting` → mark `blocked`, never wake. Paused: only `notice` items wake.

**Metering.** Status-line app writes `meter/<session_id>.json` by temp file + rename (cost, model, context tokens and %, `rate_limits`, cache tokens when present) and prints `<display name> · $<cost> · ctx <%> · 5h <%>`. Non-JSON stdin: print `—`, write nothing. Runner sums per Role and day into `budget.json` (list-price USD, local-midnight day, `guard`: `normal | claims-stopped | steps-stopped | rate-limited`). New session id starts at $0; a dropping reading starts a new baseline and is logged.

**Sleep and shutdown.** Wall clock ahead of monotonic by > 60 s → `runner.sleep` record; every Factory clock uses `AwakeDuration` (skips logged sleep). `caffeinate -i -m -s -w <runner pid>` while running and not paused; `pmset -g batt` each loop, warn once per battery period. Shutdown: `shutdown` notice → `celestia final-save` or 180 s → SIGTERM → SIGKILL after 10 s → kill leftover children → `session.ended`. End reasons: `epic-restart`, `story-end`, `runtime-update`, `signal-restart`, `window-closed`, `crash`, `lab-destroyed`, `stop`.

**Locked deploy.** After each merge to `main`, copy `.factory-runtime/` read-only to `~/.celestia/<repo>/runtime/<sha>/`, render settings from it, check its hash every loop, and restart sessions at a safe point on a new SHA.

**Installed layout on the User's Mac.** `~/.celestia/bin/celestia-guard` is shared by every repo; `~/.celestia/<repo>/bin/` holds `celestia`, `celestia-hook` and later `celestia-statusline`; the runner writes both at start.

## UX & Interaction Patterns

- The User never needs to type the CLI. The `factory` skill maps "start the factory on `<path>`", "open", "status", "pause", "resume", "stop" and "hold `<agent>`" to `celestia` commands and shows the plain summary as is.
- iTerm2 view: the CLI, never the runner, runs `osascript -e 'tell application "iTerm2" to create window with default profile command "tmux -L celestia -CC attach -d -t factory"'`. Each Agent window is a tab. `-d` prevents a double attach. If iTerm2 is missing or automation is refused, print the attach command and the reason, exit 0. `open_iterm_on_start` (default `true`) controls the auto-open. The installer prints the iTerm2 tmux setting advice ("restore windows as Tabs in the attaching window") once.
- Closing one tab closes that tmux window; the runner resumes it (`window-closed`). Closing the iTerm2 window only detaches.
- Plain-words summary style example: `Running. 2 Stories building, 1 in review. Budget used today: 39 %. No question for you.`

## Cross-Story Dependencies

- 1.1 is the base for all: tree, response shape, codes, constants, domain-import test, test command. Story 1.1 also sets the real test and lint commands in `AGENTS.md`.
- 1.3 (typed `Config`, Term Set names) feeds 1.7, 1.8, 1.15, 1.17 and 1.18. 1.2 writes the default config files that 1.3 validates.
- 1.4 (record and snapshot store) feeds 1.5 (state commit), 1.8 (`session.started`), 1.10 (`guard.alert`), 1.12 (inbox), 1.13 (`runner.sleep`), 1.14 (`control.json`) and 1.15 (`budget.json`).
- 1.6 runs `CommitStateUseCase` from 1.5 every loop. It owns the runner health problem list that 1.11 and later stories add to. Caller binding needs the session registry from 1.8.
- 1.7 calls `SyncStagingCommand`, which the `delivery` module owns; build only what start needs.
- 1.8 is needed by 1.9, 1.11, 1.12, 1.14 and 1.17. Role skills are stubs here (Role and boot read order); Epics 2–7 fill them in.
- 1.10 ships the hook app, `guarding`, `hook.alert`, the spool drain and the two shims; the guards are needed by 1.12 (`SessionStart` saves the messaging socket; `FileChanged` / `CwdChanged` doorbell), 1.15 (`StopFailure`) and 1.17 (`PreCompact` counts). Its contract is the guard-contract proposal: guard file `.claude/settings*.json` only, alert `request_id`, spool gate on `gate/state/`, `SpoolApi`, and the project guard as a transport. `SessionStart` allows with no `watchPaths` until 1.12 adds them.
- 1.18 smoke test proves the Claude Code behavior that 1.8, 1.10, 1.12 and 1.15 assume (pre-trust key, hook input field names, the deny answer and the timeout kill). `CF606` blocks a start on a new version.
- Later Epics: Epic 2 adds the full final save, active compaction, Channels, and inbox items from Agent commands. Epic 4 adds claims, which use the 1.14 pause (`CF410`) and the 1.15 guards (`CF408`, `CF409`).
