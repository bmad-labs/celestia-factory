---
title: 'Story 1.8: Launch Agent sessions in tmux with their Profiles'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '5c6c47d1cd620aaad62204d634d4dd6ce6ffc98e'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/claude-cli.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/tmux.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-session-launch-contract.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `control.start` stops after the work clone. No Agent runs, the registry has no writer, and caller binding has nothing to bind.

**Approach:** New `sessions` module owns `LaunchSessionCommand` (one function for start and resume). `StartFactoryUseCase` sends it for the five shared Agents after the work clone. The handler checks `CF602`/`CF603`, renders the Role settings, pre-trusts the folder, links User skills, builds the env and argv, opens the tmux window, registers the session and appends `session.started`.

## Boundaries & Constraints

**Always:** D18 layers. tmux, `claude`, `$SHELL -lic env` behind `TmuxApi`, `ClaudeCliApi`, `LoginEnvApi`; tests fake `subprocess.run` and assert exact argv. Never start tmux, never run `claude`. Profile flags equal on start and resume.

**Decisions (agent, autonomous run 2026-10-31):**
- Start per shared Agent: registered and live in `claude agents --json` (same `sessionId`, has `pid`) → kept; registered not live → resume with its id; not registered → new UUID. Reason: AD-1 "adopts live …, resumes the rest".
- `factory-exec` = `<python> <runtime>/celestia/apps/factory_exec.py <sid> -- <argv>`: `flock` `registry/locks/<sid>.lock` (home from `FACTORY_HOME`), fd kept across `os.execv`, so `pane_pid` is the `claude` pid. Held lock: stderr line, exit 3. Reason: no `bin/` writer yet; exec keeps one pid for caller binding.
- `CF602`: lock held (runner probes with non-blocking `flock`) or a live agents entry has the session id. `CF603`: a live agents entry with that `name` and another session id. `claude agents --json` fails or passes 2 s: refuse (`CF999`). Reason: fail closed on one-process-per-id.
- Settings templates `runtime/settings/<role>.json` for the 5 shared Roles, placeholders `{{home}}`, `{{marker}}`; rendered to `<home>/settings/<agent-id>.json`, mode `0600`. Mode `acceptEdits`; allow `Bash`, `Edit`, `Write`, `Read`, `Grep`, `Glob`, `Read(/<home>/work/lab-*/**)`. A rendered file that breaks a pin (the four AC pins, mode not `bypassPermissions`, marker) refuses with `CF608`. `--permission-mode` = rendered `defaultMode`. Hooks, status line and holdout deny come with Stories 1.10 and 1.15. Reason: per-launch marker cannot go into a read-only locked deploy; Lab Agents share a Role.
- Marker `n-<16 hex>`. `runtime_sha` = `refs/remotes/origin/main` of `work/` until Story 1.17. Transcript = `<home>/claude/projects/<cwd, every non-alphanumeric → ->/<sid>.jsonl`.
- Login env: `$SHELL -lic "printf '\0celestia-env\0'; env -0"` (10 s), parsed after the sentinel, cached after the first success; failure → runner env for this launch, warning logged. Dropped: names matching `TOKEN|SECRET|PASSW|PASSPHRASE|CREDENTIAL|PRIVATE|API_?KEY|ACCESS_?KEY|AUTH` (any case), and `PWD OLDPWD SHLVL _ TMUX TMUX_PANE`. Then Factory variables set; `PATH` = `<home>/bin:` + login `PATH`. tmux binary found on the login `PATH`.
- tmux: `has-session -t factory`, else `new-session -d -s factory -n runner-log`; window `new-window -d -P -F '#{window_id} #{pane_pid}' -t factory: -n <name> -c <cwd> -e K=V … <argv>`.
- Pre-trust: `<home>/claude/.claude.json` `projects[<abs cwd>].hasTrustDialogAccepted = true`, written (temp + rename) only when not already true. `<home>/claude/skills` → `~/.claude/skills` symlink, made only when absent.
- First prompt: "Load the factory-<role> skill and follow its boot read order." Role skill stubs `skills/factory-<role>/SKILL.md` for all 7 Roles.
- `session.started` request id `runner:session:<sid>:start`, or `…:resume:<marker>`. Registry entry `status: starting`, compaction counts kept on resume. `control.start` summary names the running Agents; `agents` data stays `[]` until Story 1.16.
- Proposal `sprint-change-proposal-2026-10-31-session-launch-contract.md` records these against the design.

**Never:** Lab Agents, wake, stop, restart, hooks app, status line, iTerm2, smoke test; write `~/.claude/`; run real tmux or `claude`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First start | no tmux session, empty registry | session made; 5 windows; 5 registry entries; 5 `session.started` (`resumed: false`) | N/A |
| Start again | all 5 live | nothing launched; summary names 5 | N/A |
| Dead entry | `po` registered, not live | `--resume <id>`, `resumed: true` | N/A |
| Lock held | `flock` held on the id | nothing launched for it | `CF602` |
| Name taken | live entry `name: Nahida`, other id | nothing launched | `CF603` |
| Bad template | `defaultMode: bypassPermissions` | nothing launched | `CF608` |
| Login env fails | shell times out | launch with runner env | warning |

</frozen-after-approval>

## Code Map

- `shared/domain/entities/session.py`, `repositories/registry_repository.py`, `files/repositories/json_registry_repository.py` -- Session gains every required registry field; add `save(session)` (replace by `agent_id`, keep other raw entries, temp + rename, `0600`, `updated_at`)
- `shared/domain/apis/claude_cli_api.py`, `api/impl/claude_cli_process_api.py` -- add `agents(pin)`, `launch_argv(pin, launch)`; impl gains the Factory config dir for `CLAUDE_CONFIG_DIR`
- `modules/control/usecases/start_factory_usecase.py`, `fakes.py`, tests -- add registry; launch after work clone; new headline
- `apps/runner_app.py` -- `OutsideCalls` gains `tmux`, `login_env`; build the launch handler; one `JsonlRecordRepository`
- `shared/domain/types/factory_home.py` -- `claude_config`, `settings`, `session_lock(sid)`, `gh_config`, `bin`
- Reuse: `Record.create`, `JsonlRecordRepository.append`, `TermSet.display_name`, `GitApi.ref_sha`, `CommandBus`

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/`: `enums/session_status.py`; `types/{agent_status,session_launch,tmux_window}.py`; `rules/{session_environment,render_settings,transcript_path,first_prompt}.py`; `apis/{tmux_api,login_env_api,session_lock_api}.py`; `repositories/{claude_config,settings}_repository.py`; `constants/timings.py` (`CLAUDE_AGENTS_TIMEOUT` 2 s, `LOGIN_ENV_TIMEOUT` 10 s) -- domain
- [x] `shared/api/impl/{tmux_cli_api,login_shell_env_api,flock_session_lock_api}.py`, `files/repositories/{file_claude_config,file_settings}_repository.py` -- implementations
- [x] `modules/sessions/commands/{launch_session_command.py,handlers/launch_session_handler.py,__init__.py}` -- launch
- [x] `apps/factory_exec.py` -- lock wrapper
- [x] `runtime/settings/{po,architect,delivery-manager,review-lead,operations-director}.json`; `skills/factory-<role>/SKILL.md` ×7 -- templates, stubs
- [x] `test_*.py` beside each -- matrix rows; rules by table; exact tmux and `claude` argv through a fake `run`
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-session-launch-contract.md`

**Acceptance Criteria:**
- Given the runner built with fake `run` for tmux, `claude` and the shell, when `control.start` passes its checks, then the recorded argv are `has-session`, `new-session`, and 5 `new-window` calls whose command is `factory_exec.py <uuid> -- <claude> --session-id <uuid> --name <display> --settings <home>/settings/<role>.json --setting-sources project --strict-mcp-config --permission-mode acceptEdits --model … --effort … --autocompact … "<prompt>"`, and the registry binds each pane pid to its fixed id.

## Implementation Notes

- `factory-exec` runs as `<sys.executable> <runtime>/celestia/apps/factory_exec.py`; it validates the session id as a UUID before it builds the lock path. `FactoryHome.session_lock(sid)` is the one lock path for it and the runner probe.
- The handler gets an absolute `FactoryHome` (runner tests use a relative home for the socket length). `runtime_sha` is a runner-app function over `GitApi.ref_sha`; no `origin/main` in `work/` raises `CF999`.
- Registry entries now need every schema field; old 4-field entries are skipped as bad. `entities/fakes.py` `make_session` builds test sessions. `factory_files.replace_file` (temp, `fsync`, rename, mode) serves the registry, the settings files and `.claude.json`.
- `shared/api/impl/run_fakes.py` `FakeRun` fakes `subprocess.run`; runner tests use the real `ClaudeCliProcessApi` and `TmuxCliApi` on it, so they assert real argv.
- `render_settings` raises `TypeError` for JSON that is not an object (ruff TRY004); the handler maps both to `CF608`.
- After review (section 6 of the proposal): the env goes in `registry/env/<sid>.env` (`0600`), read and deleted by `factory_exec.py <sid> <env-file> -- …`; a window whose launch failed after it opened is killed; resume needs the transcript file; a held lock counts as live; the start writes `bin/celestia` and trusts the five folders in one write; templates render `{{agent_id}}`, `{{role}}`; `build_runner` makes the home absolute except the socket path; the start wait is 14 min 52 s.
- `control.status` still says "No Agent runs yet"; Story 1.16 builds the status.
- Risks for the smoke test (Story 1.18): the Factory config folder needs a `/login` before the first real launch; a fresh config may show onboarding; `.claude.json` is also written by running sessions (the runner writes it only for a folder not yet trusted).
- Smells accepted: Long Parameter List, `LaunchSessionHandler.__init__` (15, 3 with defaults; constructor injection, one composition root) and `StartFactoryUseCase.__init__` (11). Duplicated Code, the 5 settings templates differ only by Role (Protected per-Role contracts; Stories 1.10 and 1.15 add per-Role hooks). Data Clumps, `(command, launch, marker, runtime_sha, started)` in `_session` and `_record_start` (two private callers). Speculative Generality, `AgentStatus.status` and five `SessionStatus` values unused yet (schema values; Stories 1.11 and 1.12 read them). None found for the other guide words.

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | blind | Session `cwd` can be relative | medium | Only the handler gets the absolute home | patch |
| 2 | blind, edge-case, verification-gap | Failure after the tmux window opens leaves an unregistered live `claude`; later starts get CF603 | high | Window opened before `runtime_sha`, save and append | patch |
| 3 | blind, edge-case | Resume with a missing transcript fails every start; a held lock not listed as live leads to CF602 | medium | No fallback; live check ignores the lock | patch |
| 4 | blind, edge-case | `new_window` parse error raises raw `ValueError`; tmux timeout outside `timings.py` | low | Direct | patch |
| 5 | blind | Session environment on the tmux argv is visible in `ps`; denylist misses secret names; terminal variables override tmux | high | `-e NAME=value` per variable | patch |
| 6 | blind, edge-case, verification-gap | `execv` failure gives a traceback; lock across exec and `sys.path` bootstrap never tested as a script | medium | Pre-verified: `pass` on `set_inheritable` keeps tests green | patch |
| 7 | blind, edge-case | Failed login-shell capture re-runs a 10 s shell per tmux call | medium | Fallback not cached | patch |
| 8 | blind, edge-case | `trust()` races live sessions; bad `.claude.json` raises raw errors | medium | Read-modify-replace between launches | patch |
| 9 | blind | AC "`bin/` shim on PATH" not met | medium | Nothing creates the shim | patch |
| 10 | blind | Partial start does not say which Agents run | low | Direct message change | patch |
| 11 | edge-case | Start answer timeout does not count the launches | medium | Budget counts git calls only | patch |
| 12 | blind, verification-gap | Templates hard-code `FACTORY_AGENT_ID`; only `po.json` tested | medium | Pre-verified mutation stays green | patch |
| 13 | verification-gap | `real_outside_calls` wiring (config folder, tmux search path) and the `runtime_sha` guard untested | medium | Pre-verified mutations stay green | patch |
| 14 | blind | Test call state in a function attribute; test name reads wrong | low | Direct | patch |
| 15 | blind, edge-case | No check that the session still runs after the window opens | medium | Launch crash window and retry belong to Story 1.11 | defer |
| 16 | blind | Lock descriptor inherited by every child of `claude` | maybe-false | Node's `child_process` passes only stdio by default; settle with a real smoke test | rejected |
| 17 | blind | `dev.json` and `validator.json` templates missing | low | Lab Agents launch in Epic 4 | rejected |
| 18 | blind | Allow list `Bash`, `Edit`, `Write` too broad | false | Pinned by `configuration.md` ("Pinned in every `--settings` file") | rejected |
| 19 | blind | 15-parameter handler constructor | low | Constructor injection of separate outside calls | rejected |
| 20 | edge-case | Real run makes 5 `has-session` calls vs the AC sequence | low | Idempotent check; harmless | rejected |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass
