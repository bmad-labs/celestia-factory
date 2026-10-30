---
title: 'Story 1.7: Start checks before any Agent runs'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '4ff1f62f855e242014e55d86bfb9debbbca423c3'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/git.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-start-checks-contract.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `control.start` answers `running` with no check. A missing Blueprint part, a bad setting or a wrong Claude Code version is found only later, and no work clone exists for the Agents.

**Approach:** `StartFactoryUseCase` checks the Blueprint, the config and the Claude Code pin, then sends `SyncStagingCommand` (new `delivery` module) and prepares the work clone with its `staging/` and Role worktrees. Any failed check refuses the start with its code.

## Boundaries & Constraints

**Always:** D18 layers; outside calls behind `GitApi`, `ClaudeCliApi`, `BlueprintRepository`, `ConfigRepository`; git rules of `GitCliApi` (argv, isolation, token per call). Clones come from the GitHub URL, never from the User's checkout. Checks in this order: Blueprint, config, pin, sync, work clone.

**Decisions (agent, autonomous run 2026-10-31):**
- Blueprint parts are globs under `blueprint_path` that must match one file: intent `intent/**`; PRD `prds/**`; architecture `architecture/**`; technical design `design/**` or `architecture/**/designs/**`; spec `**/SPEC.md`; Holdout Scenarios `holdouts/**`. Reason: Protected globs (AD-9) name these folders; this repo keeps technical design under `architecture/*/designs/`; BMAD writes `SPEC.md`. Proposal adds the table.
- Missing required part: `CF604`, message "The Blueprint at `<path>` has no PRD, no technical design; add them and start again". `blueprint_path` not an absolute folder: `CF101`. Reason: `control.start` errors give `CF604` for a missing Blueprint part.
- Missing spec or Holdout Scenarios: one sentence in this start's summary ("Warning: the Blueprint has no spec and no Holdout Scenarios; the Factory goes on without them.") and one log line. Not repeated by `status`.
- The Blueprint is read where the User points (the User's checkout), names only, never written. Reason: the AC checks before any clone exists.
- Config is reloaded at every start (`ConfigRepository.load()`, `CF604`/`CF608`), so a setting fixed after the runner started counts.
- `CF605`: `ClaudeCliApi.version(pin)` runs `<home>/../tools/claude/<pin>/claude --version` and returns the first word, or None when the binary is missing, fails or passes `CLAUDE_VERSION_TIMEOUT` (10 s, assumption: a first run waits for the Gatekeeper scan). Mismatch or None refuses, naming the path and what it found. Proposal: `version() -> str` becomes `version(pin) -> str | None`.
- Sync staging (handler logic, `delivery`): gate clone if absent, fetch, `gate/merge/` detached worktree reset to `origin/staging` (else `origin/main`, which creates `staging`), `merge --no-edit origin/main` as the App bot, push `HEAD:refs/heads/staging` when HEAD differs. Conflict: list the paths, `merge --abort`, new `CF609 STAGING_CONFLICT` (refused) naming them. Reason: no code fits; at start no Delivery Manager runs to take an Escalation.
- Work clone: `work/` cloned `--no-checkout` from GitHub if absent, fetched, pruned; `staging/` detached at `origin/staging` (created, or `reset --hard` when present); `po/`, `architect/`, `delivery-manager/`, `review-lead/`, `operations-director/` detached at `origin/staging`, created only when absent. Reason: detached HEAD keeps an Agent commit off `staging`; AD-7 has no standing per-Role branch, and one branch cannot sit in two worktrees. Read-only enforcement is Story 1.10's hooks (AD-8 MVP).
- App token for start: built from the config on first use (wrapper in `runner_app.py`), shared with publishing when the config loaded at runner start.
- Minimal `CommandBus` (`register(type, handler)`, `execute(command)`) and `Command` base; `with_token` moves to `shared/common/utils/`.

**Never:** launch Agents, smoke test `CF606`, Blueprint drift, Escalations (later Stories); write the User's checkout; run real `claude`, GitHub, keychain.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| All pass | full Blueprint, valid config, pinned claude | ok `running`; work clone with 6 worktrees; `staging` holds `main` | N/A |
| Part missing | no `prds/`, no `design/` | refused `CF604` naming PRD, technical design | nothing cloned |
| Optional missing | no `SPEC.md`, no `holdouts/` | ok, summary has one warning | N/A |
| Not a folder | path absent or relative | `CF101` | N/A |
| Config | empty `budget_usd_per_day` / bad value | `CF604` / `CF608` with the key | N/A |
| Pin | binary missing or `2.1.312` | `CF605` naming path and version | N/A |
| No `staging` | origin has `main` only | `staging` created from `main` and pushed | N/A |
| Conflict | `main` and `staging` edit one line | `CF609` naming the file; merge aborted; nothing pushed | N/A |
| Restart | worktrees exist, Role worktree dirty | `staging/` moved to new `origin/staging`; Role worktree untouched | N/A |

</frozen-after-approval>

## Code Map

- `modules/control/usecases/start_factory_usecase.py`, `models/requests/start_factory_request.py` -- checks and work clone; absolute path check
- `apps/runner_app.py` -- wire repositories, `ClaudeCliProcessApi`, bus, delivery handler; `OutsideCalls` gains `claude`
- `shared/api/impl/git_cli_api.py`, `shared/domain/apis/git_api.py` -- reuse `_call`, `_local`, `_network`, `_author`; add 3 methods
- `modules/publishing/usecases/{fakes,with_token}.py` -- extend `FakeGit`; move `with_token`
- `shared/config/load_config.py` -- wrap, do not change
- `apps/test_cli_app.py` start test, `modules/control/test_control_controller.py` -- update for the checks

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/rules/blueprint_parts.py`, `repositories/{blueprint,config}_repository.py`, `apis/claude_cli_api.py`, `apis/git_api.py`, `enums/role.py` (`SHARED_ROLES`), `constants/{branches,timings}.py`, `types/factory_home.py` (`work`, `claude_tools`) -- domain
- [x] `shared/files/repositories/file_blueprint_repository.py`, `shared/config/toml_config_repository.py`, `shared/api/impl/{claude_cli_process_api,git_cli_api}.py` -- implementations
- [x] `shared/bus/command_bus.py`, `shared/common/models/seedwork/command.py`, `shared/common/utils/with_token.py` -- bus, base, moved helper
- [x] `modules/delivery/` (`commands/sync_staging_command.py`, `commands/handlers/sync_staging_handler.py`, `delivery_module.py`) -- sync
- [x] `modules/control/` use case, request, controller wiring; `apps/runner_app.py`; `utils/error_codes.py` (`CF609`) -- start
- [x] `test_*.py` beside each -- matrix rows; rule by table; git rows against local bare repos under `tmp_path`; one check that the User's checkout is unchanged
- [x] `sprint-change-proposal-2026-10-31-start-checks-contract.md` -- proposal

**Acceptance Criteria:**
- Given the runner built with a fake `claude` and a local bare origin, when `control.start` runs, then `work/` has the 6 worktrees, the `staging` branch on origin contains `main`, and the User's checkout keeps its HEAD, branches and status.

## Implementation Notes

- `ClaudeCliApi` has `binary(pin)` beside `version(pin)`, so the `CF605` message names the path; Story 1.8 needs the path for the launch argv. `FactoryHome.claude_tools` = `<home>/../tools/claude`.
- `COMMAND_HANDLERS` sits in `modules/delivery/commands/__init__.py`, as the source tree in `01-project-structure/README.md` says.
- `AppTokenOnFirstUse` (`shared/api/impl/`) is the one token API of the runner: built on first use, rebuilt when `github_app_id` or `github_installation_id` change. A start whose config load passes closes the `config` problem and adds the publishing timer entries when an invalid config kept them out.
- The git test helpers (`run_git`, bare origin) moved from `test_git_cli_api.py` to `shared/api/impl/git_test_repos.py`, now shared by three test files; `push_change` is new.
- `apps/test_cli_app.py` start test: the runner now refuses the empty `bp` folder with `CF101` (exit 2); the test still proves the plist, the restart and the absolute path.
- Smells accepted: Long Parameter List, `StartFactoryUseCase.__init__` (9, constructor injection, one composition root). Data Clumps, `git`, `app_token`, origin URL in the handler and the use case (two callers). Duplicated Code, the 2-line "clone when absent" in `PrepareStateUseCase`, `SyncStagingHandler` and the work clone, and a third small `FakeHealth`. None found for the other nine guide words.
- After review (addendum in the proposal): `work/` is cloned from the gate clone; `celestia start` waits `RUNNER_START_ANSWER_TIMEOUT` (12 min); Sync staging refuses an `origin` with no `main` (`CF604`) and merges and pushes once more after a rejected push; a merge failure that is not a conflict is aborted; `staging/` files lose their write bits after each checkout (`FilePermissionsApi`); the Blueprint walk skips hidden entries and `node_modules/`; one `CommandBus` per runner, filled from `COMMAND_HANDLERS`; `delivery_module.py` removed (nothing to register but commands).

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | blind, edge-case, verification-gap | After a late config fix, start succeeds but the `config` problem stays and publishing timers are off; token adapter in `apps/`, speculative parameter, cached forever | medium | Only the build-time branch clears and registers | patch |
| 2 | blind, edge-case | `control.start` does long network work on the worker; CLI gives up at 30 s | medium | Two network clones plus merge and push | patch |
| 3 | blind, edge-case | Origin without `main` fails as CF999; push race on `staging` not handled | medium | Hard-coded `origin/main`; no retry | patch |
| 4 | edge-case | Non-conflict merge failure leaves the merge worktree mid-merge | low | Direct `merge --abort` | patch |
| 5 | blind | AC "read-only `staging/`" not met | medium | Plain worktree add | patch |
| 6 | blind, edge-case | Blueprint scan walks `.git`/`node_modules`; hidden files count as a present part | medium | `rglob("*")` | patch |
| 7 | blind | CF604 has two meanings | low | Error text says "setting"; start uses it for Blueprint parts | patch |
| 8 | blind | Command bus per controller; exported handler list unused | low | Composition root wiring | patch |
| 9 | blind | Docstring names a Story | low | AGENTS.md §3 | patch |
| 10 | blind | `git_fakes.py` makes real repos | low | Misleading name | patch |
| 11 | verification-gap | Real `claude` tools folder wiring untested | medium | Pre-verified mutation stays green | patch |
| 12 | blind | Wrong comment in the CLI start test | low | Direct | patch |
| 13 | blind | Blueprint checked in the local folder, not on `origin/main` where Agents read it | medium | Needs the CLI to send a repo-relative path and a check after sync | defer |
| 14 | edge-case | `work/<role>` folder without `.git` fails every start | low | Only after a hand edit of `work/` | rejected |
| 15 | blind | Fakes of shared APIs live in one module's folder | low | Moving them is churn with no defect | rejected |
| 16 | blind | `work/` origin URL change not detected | low | Fixed by setting `origin` on each start (item 2) | rejected |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass, except `test_error_codes.py` until the proposal adds the `CF609` row
