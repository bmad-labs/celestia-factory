---
title: 'Story 1.6: Runner, control socket and celestia CLI'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'ebe200b2c2c4d1e4a579d0262960ff8cb925531c'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/runner-socket.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/macos-host.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing runs the Factory in the background and nothing answers the User. Story 1.5 use cases have no timer, and no process owns the stores.

**Approach:** Add the runner app (launchd job, asyncio Unix-socket JSON-RPC server, timers, health problem list), caller binding by peer process tree, the `control` module with `control.start` and `control.status`, the `publishing` controller, and the `celestia start` and `celestia status` CLI commands.

## Boundaries & Constraints

**Always:** Socket `<home>/registry/runner.sock`, mode `0600`, one JSON line in and out, one request per connection; every Factory outcome in `result` with the response shape; `error` only for `-32700`, `-32600`, `-32601`. CLI: plain summary, or the response object with `--json`; exit from the status. D18 layers. Tests fake `launchctl`, GitHub and git remote; files only under `tmp_path`.

**Decisions (agent, autonomous run 2026-10-31):**
- Every controller call (RPC and timers) runs on one worker thread (`ThreadPoolExecutor(max_workers=1)`); the event loop only does socket I/O. Reason: settles the 1.4 single-thread contract (index, `tail` vs rollover) and 1.5's "commit on the store thread". Cost: a call waits behind a running loop.
- Caller binding: transport reads `LOCAL_PEERPID` (`getsockopt(0, 0x002)`), `ProcessTreeApi.ancestors(pid)` (`ps -A -o pid=,ppid=`), rule `bind_caller` picks the nearest pid in `registry/sessions.json`. User caller: `control.*` only, else `CF207`. Session caller on `control.*`: `CF201`. Reason: `error-codes.md` and the design README give `CF207` for an unregistered tree; the AC's `CF201` is fixed by proposal.
- Minimal registry read: `RegistryRepository.sessions()` and `Session(agent_id, role, session_id, pid)`; Story 1.8 adds writes.
- Health list: `registry/health.json`, `HealthProblemRepository` `problems()`, `add(key, message, now)` (keeps `since`), `remove(key)`. A timer entry that fails 3 runs in a row adds `timer:<entry>`; its next success removes it. Reason: settles the 1.5 repeated-rebase-conflict deferral without a business rule per use case.
- Timers: `tick` 5 s (no entries yet), `loop` 60 s (`PublishingController.loop`: `PrepareStateUseCase` then `CommitStateUseCase`; first run at start), `token` 55 min (`RenewAppTokenUseCase`, first run at start). Fixed delay between runs.
- Config is loaded at runner start; on failure the runner still serves the socket, records health problem `config`, and starts no `publishing` timer.
- `control.start` (`StartFactoryUseCase`) checks `blueprint_path` (`CF101`) and answers `state: running` with no Agent; `control.status` (`GetStatusUseCase`) gives `state: running`, `agents: []`, `budget_used: 0`, `open_escalations: 0`, health problems in `summary`. Both return `FactoryStatusPresenter`. Stories 1.7, 1.14–1.16 fill them in.
- CLI commands this Story: `start <blueprint path>`, `status`. Home: `FACTORY_HOME`, else `~/.celestia/<owner>-<name>` from `git remote get-url origin` of the cwd.
- `celestia start` when the socket does not answer: create `logs/`, write the plist, `launchctl bootout gui/<uid>/<label>` (failure ignored), `launchctl bootstrap gui/<uid> <plist>`, poll the socket 10 s, then send `control.start`. Plist `ProgramArguments`: absolute `uv`, `run --no-project <runtime>/celestia/apps/runner_app.py --home <home> --repo <owner>/<name>`; `PATH` = `uv` folder + `/usr/bin:/bin:/usr/sbin:/sbin`. Reason: the runner needs the repo to clone; proposal adds `--repo`.
- Runner down: `CF601`, message "The Factory runner is not running; run the command again in a minute", exit 1.
- A request without `id` gets `-32600`: every call is answered.
- Runner app PEP 723: `jsonschema==4.26.0`.

**Never:** real `launchctl`, keychain, GitHub, `git push`, `~/.celestia/`, `~/Library/`; `control.pause/resume/stop/hold`, `open`, Agent launch, sleep handling (later Stories).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Status | User shell, runner up | exit 0, summary; `--json` object | N/A |
| Bad JSON | `{x` | `error.code -32700` | N/A |
| Not a request | `[]`, no `id`, no `method` | `-32600` | N/A |
| Unknown method | `control.nope` | `-32601` | N/A |
| User on agent method | no registered ancestor | result `CF207` | N/A |
| Agent on control | ancestor pid in registry | result `CF201` | N/A |
| Handler raises | `FactoryError` / other | result with its code / `CF999` | logged |
| Runner down | no socket | `CF601`, exit 1 | N/A |
| Start, runner down | no socket | plist written, bootout + bootstrap, socket waited, `control.start` sent | socket not up in 10 s: `CF601` |
| Loop fails 3 times | `CommitState` raises `CF503` | health problem `timer:publishing.loop` | next success removes it |

</frozen-after-approval>

## Code Map

- `runtime/celestia/apps/cli_app.py` -- add `start`, `status`; keep `install-check` and its tests
- `runtime/celestia/modules/publishing/usecases/` -- 3 use cases to call; unchanged
- `runtime/celestia/shared/api/impl/{git_cli_api,jsonschema_validator,github_app_token_api,macos_keychain_api}.py` -- wire in runner app; add `GitApi.remote_url`
- `runtime/celestia/shared/files/repositories/{file_write_journal,rejected_change_file_repository,factory_files}.py` -- journal `registry/write-journal.txt`, rejected repo on `gate/state`; `write_all`, `fsync_directory` reuse
- `runtime/celestia/shared/config/load_config.py` -- `load_config(<runtime>/config, validator)`, `ConfigError`
- `runtime/celestia/utils/{response,error_codes}.py` -- add `Response.from_dict`

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/types/{factory_home,caller,health_problem}.py`, `github_repo.py` (`from_remote_url`) -- paths (`factory_root` = `gate/state/.factory`), caller, problem
- [x] `shared/domain/entities/session.py`, `repositories/{registry_repository,health_problem_repository}.py`, `apis/{process_tree_api,runner_api,launchd_api}.py`, `rules/bind_caller.py`, constants -- domain
- [x] `shared/files/repositories/{json_registry_repository,json_health_problem_repository}.py` -- files
- [x] `shared/api/impl/{macos_process_tree_api,runner_rpc_api,macos_launchd_api}.py`, `git_cli_api.py` -- outside calls
- [x] `shared/transports/rpc/rpc_server.py`, `shared/transports/timers/timers.py`, `shared/transports/cli/runner_commands.py` -- drivers
- [x] `modules/control/`, `modules/publishing/publishing_controller.py` + `publishing_module.py` -- controllers, use cases, presenter
- [x] `apps/runner_app.py`, `apps/cli_app.py` -- composition roots
- [x] `test_*.py` beside each file -- one test per matrix row; real socket under `tmp_path` via a short relative path
- [x] `deferred-work.md` -- remove settled 1.4, 1.5 entries; narrow the 1.3 entry
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-runner-socket-contract.md` -- proposal

**Acceptance Criteria:**
- Given a plist folder in `tmp_path`, when `celestia start` runs with the runner down, then the plist has `Label dev.celestia.<repo>.runner`, `KeepAlive`, `RunAtLoad`, logs in `<home>/logs/`, and the fake `launchctl` saw bootout then bootstrap.
- Given the runner app built with fakes, when it serves, then the socket is mode `0600`, `celestia status` answers, and stop removes the socket.

## Implementation Notes

- `bind_caller` returns None for an empty chain (the peer exited before `ps` ran); the transport then answers `CF207` for every method, also `control.*`. Without it, a process that sends and exits at once would bind as the User.
- An invalid request id is answered with `id: null`, as JSON-RPC asks.
- `Runner.serve(stop)` runs the server and the three timers, then cancels them, closes and removes the socket, and shuts down the worker. `main` sets `stop` on SIGTERM and SIGINT. Checked once by hand from the scratchpad: `uv run` forwards SIGTERM to the runner, and the socket is gone after it.
- The `config` health problem is written on the main thread while the runner is built, before the worker starts; nothing else runs then.
- Tests run the real socket under `tmp_path` with a relative path (`monkeypatch.chdir`), because the absolute `tmp_path` is longer than macOS's 104-byte socket limit. The CLI start test uses a fake launchd whose `restart` serves the runner in-process.
- `apps/test_runner_app.py` and `apps/test_cli_app.py` reuse `_install` from `shared/config/test_load_config.py` and the publishing fakes from `modules/publishing/usecases/fakes.py`.
- Mutations checked: letting the User call any method, or rooting the rejected-change store at `gate/` instead of `gate/state/`, each turns a test red.
- Risk found, deferred: a detached grandchild of an Agent is reparented to pid 1 and binds as the User (`deferred-work.md`). It breaks AD-2's claim that an Agent cannot fake its process tree; the fix needs a spine decision.
- After review: `control.status` (`READ_ONLY_METHODS`) runs on the loop's default executor, not the worker, so it answers during a long `loop`. Every timer waits one interval before its first run, so the first `control.start` never waits behind a clone; this replaces the "first run at start" decision. A good run always closes its `timer:<entry>` problem; runner start closes `timer:*` problems of entries it does not run. A health-file write error is logged and the timer goes on. The server holds `flock` on `registry/runner.lock`; a second runner exits 1. A corrupt `health.json` is rewritten empty; a bad `sessions.json` entry is skipped. `RunnerRpcApi` maps every unusable answer to `CF601`. launchd `restart` waits up to 5 s for `launchctl print` to fail after `bootout`. `celestia start` builds the launchd job only when the runner is down and sends an absolute `blueprint_path`. A socket path over 103 bytes gives `CF101`. HTTPS origins with userinfo are accepted. The config test helpers moved to `shared/config/fakes.py`.
- Smells accepted: Long Parameter List, `runner_commands.start` (7; the last 3 are test seams with defaults). Duplicated Code, small test fakes (`FakeProcessTree`, `FakeHealth`) in two test files each. Primitive Obsession, timer names `tick`, `loop`, `token` as dict keys (3 values, one place each). Long Method none; Speculative Generality: the `tick` timer has no entry yet, kept because the AC asks for it.

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | blind, edge-case, verification-gap | Timer health problem never cleared after a restart or when its entry is dropped; a health write error kills the timer task | medium | Failure count only in memory | patch |
| 2 | verification-gap | Clearing a stale `config` problem untested | medium | Pre-verified mutation stays green | patch |
| 3 | blind, edge-case | `control.status` and the first `control.start` wait behind a long loop on the single worker; CLI shows CF601 | medium | One worker; loop and token fire at start | patch |
| 4 | edge-case | Corrupt `health.json` crash-loops the runner; corrupt `sessions.json` breaks every bind | medium | Raw `ValueError`/`KeyError` | patch |
| 5 | blind | No single-instance guard; a second runner takes the socket and commits too | medium | `unlink` before bind | patch |
| 6 | edge-case | Request read `OSError`/`RecursionError` kills the handler silently; oversized request untested | low | Direct catch; pre-verified gap | patch |
| 7 | blind, edge-case, verification-gap | Bad runner answers (reset, non-JSON, no `result`, cut-off, path too long) give CF999; failure branches untested | medium | Raw exceptions in `RunnerRpcApi` | patch |
| 8 | blind, edge-case | Socket path can pass 104 bytes | medium | No guard in `factory_home` | patch |
| 9 | blind, edge-case | Unknown code in an answer raises `StopIteration` | low | `next` without default | patch |
| 10 | blind, edge-case | `bootout` then `bootstrap` race; launchctl and `ps` errors escape as CF999 | medium | No wait; unwrapped subprocess errors | patch |
| 11 | blind, edge-case | `start` needs `uv` and a GitHub origin when the runner is already up; relative Blueprint path sent as typed | medium | Job built before `is_running()`; runner cwd is `/` | patch |
| 12 | verification-gap | CLI `FactoryError` branch untested | medium | Pre-verified mutation stays green | patch |
| 13 | edge-case | Origin URL with userinfo refused | low | Direct parser change | patch |
| 14 | blind | `status` params checked inline, `start` through a request model | low | Module layout has `models/requests/` | patch |
| 15 | blind | Test-convention breaks, timing-dependent waits, private helper imported across test modules | low | AGENTS.md §9; direct | patch |
| 16 | edge-case | First `uv run` may need more than the 10 s socket wait | low | Design value; the CF601 message says run again in a minute | rejected |
| 17 | edge-case | `a-b/c` and `a/b-c` share a home | low | `<owner>-<name>` is the design canon | rejected |
| 18 | edge-case | Agent child that double-forks binds as the User | medium | Needs a spine decision; already in deferred-work | defer |
| 19 | blind | `start` cannot detect a stale runner version | medium | Runtime version checks belong to the locked deploy (Story 1.17) | defer |
| 20 | blind | Server request-read limit reuses the 30 s answer timeout | low | Needs a new tuned value with no measurement | rejected |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass
