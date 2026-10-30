# Sprint Change Proposal — Runner socket and launchd contract

- Date: 2026-10-31
- Trigger: Story 1.6 planning (`.ai-aftifacts/implementation-artifacts/spec-1-6-runner-control-socket-and-celestia-cli.md`)
- Mode: Batch
- Status: Applied by the lead agent, 2026-10-31 (User authorized auto-apply when not against intent)
- Scope: Minor

## 1. Issue Summary

Story 1.6 found five gaps between the docs and what the runner needs:

1. The Story 1.6 AC gives `CF201` to a caller outside every session that calls a non-`control.*` method. `error-codes.md` and the design README "Identity" give `CF207` ("every `agent.*` call from an unregistered process tree").
2. The launchd `ProgramArguments` pass only `--home`. The runner must clone the product repo, and `<repo>` (`<owner>-<name>`) cannot be split back into owner and name when either holds a `-`.
3. The "runner health problem list" (Stories 1.6, 1.11, 1.16, 4.x digest) has no file and no interface.
4. `runner-socket.md` says calls run "concurrently". The record and snapshot stores keep in-memory indexes and must be used from one thread (Story 1.4), and a state commit must see no write mid-way (Story 1.5).
5. `ProcessTreeApi.peer_pid(connection)` needs a socket type in the domain, which imports no `socket`. The CLI also needs a `launchd` port and the `origin` URL of the checkout.

## 2. Impact Analysis

- **Epic 1:** Story 1.6 AC wording (item 1). Stories 1.11 and 1.16 read and write the health list through the new interface.
- **Design:** `macos-host.md`, `runner-socket.md`, `shared-domain.md`, `01-project-structure/README.md` layout.
- **PRD, spine, intent:** no change. AD-2 already says a caller outside every session may use only `control.*`; it names no code.
- **Code:** built in Story 1.6 as described below.

## 3. Recommended Approach

Direct Adjustment: align the AC with the error-code table, and write down the four contracts Story 1.6 built. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `epics.md` — Story 1.6

OLD:
```
**Then** a caller with no registered `claude` ancestor may use only `control.*`, and gets `CF201` for anything else
```
NEW:
```
**Then** a caller with no registered `claude` ancestor may use only `control.*`, and gets `CF207` for anything else
```

### 4.2 `designs/04-egress-api/macos-host.md` — launchd

OLD:
```
`launchctl bootstrap gui/<uid> <plist>`; `celestia stop` sends `control.stop`, then `launchctl bootout`.
```
NEW:
```
`launchctl bootstrap gui/<uid> <plist>` when the runner socket does not answer (first `launchctl bootout gui/<uid>/<label>`, whose failure is ignored, so a changed plist takes effect); it creates `logs/` first, because launchd does not create the folder of its log files. `celestia stop` sends `control.stop`, then `launchctl bootout`.
```

OLD:
```
| `ProgramArguments` | `uv run --no-project <runtime>/celestia/apps/runner_app.py --home ~/.celestia/<repo>` |
```
NEW:
```
| `ProgramArguments` | `<absolute uv> run --no-project <runtime>/celestia/apps/runner_app.py --home ~/.celestia/<repo> --repo <owner>/<name>` (`<owner>/<name>` from the checkout's `origin` remote) |
```

OLD:
```
| `EnvironmentVariables` | `PATH` with `uv` only; the full login env is captured at start (below) |
```
NEW:
```
| `EnvironmentVariables` | `PATH` = the `uv` folder + `/usr/bin:/bin:/usr/sbin:/sbin`; the full login env is captured at start (below) |
```

### 4.3 `designs/03-ingress-api/runner-socket.md`

OLD:
```
| Concurrency | The server serves calls concurrently on one event loop; record appends take the file lock; privileged actions run one at a time (AD-16) |
```
NEW:
```
| Concurrency | One event loop reads and writes the socket; every controller call, from the socket or a timer, runs on one worker thread, so the stores are used from one thread and a state commit sees no write mid-way. A call waits while a loop entry runs; privileged actions run one at a time (AD-16) |
```

OLD:
```
| Framing | JSON-RPC 2.0, one JSON object per line (`\n`), UTF-8. One request per connection; the server answers and closes |
```
NEW:
```
| Framing | JSON-RPC 2.0, one JSON object per line (`\n`), UTF-8, at most 1 MiB. One request per connection; the server answers and closes. Every request carries an `id` (string or integer); a notification gets `-32600` |
```

Add a row after `Callers`:
```
| Binding | The peer pid (`getsockopt(SOL_LOCAL, LOCAL_PEERPID)`) and its parent chain (`ps -A -o pid=,ppid=`). Nearest pid in `registry/sessions.json` → that session's fixed id and Role. No such pid → the User. A peer that exited before binding gets `CF207` for every method. The User on a non-`control.*` method: `CF207`; a session on `control.*`: `CF201` |
```

### 4.4 `designs/01-project-structure/shared-domain.md`

Value objects, add after `FileChange`:
```
| `FactoryHome` | `~/.celestia/<repo>/` and every runner path under it: `socket`, `sessions_file`, `health_file`, `write_journal`, `logs`, `gate`, `state_worktree`, `factory_root` (= `gate/state/.factory`) |
| `Caller` | Fixed id, Role and session id of a runner call; none of them for the User |
| `HealthProblem` | `key` (its source, e.g. `timer:publishing.loop`, `config`), `message`, `since` |
```

Rules, add:
```
| `bind_caller` | peer pid chain, registered sessions → nearest session's `Caller`, the User, or none for an empty chain | AD-2 |
```

Repositories, add after `RegistryRepository`:
```
| `HealthProblemRepository` | `JsonHealthProblemRepository` (`registry/health.json`) | `problems()`, `add(key, message, now)` (keeps `since` of an open key), `remove(key)`. A timer entry that fails 3 runs in a row opens `timer:<entry>`; its next good run closes it. Invalid config at runner start opens `config` |
```

APIs:

OLD:
```
| `RunnerApi` | `RunnerRpcApi` | `call(method, params) -> Result` — JSON-RPC to the runner socket; used by the hook app and the `celestia` CLI only |
```
NEW:
```
| `RunnerApi` | `RunnerRpcApi` | `is_running() -> bool`, `call(method, params) -> response object` (`CF601` when the runner does not answer) — JSON-RPC to the runner socket; used by the hook app and the `celestia` CLI only |
```

OLD:
```
| `ProcessTreeApi` | `MacosProcessTreeApi` | `peer_pid(connection)`, `ancestors(pid) -> list[pid]` (`LOCAL_PEERPID`, `sysctl` kern.proc) — caller binding (AD-2) |
```
NEW:
```
| `ProcessTreeApi` | `MacosProcessTreeApi` | `ancestors(pid) -> list[pid]` (`ps -A -o pid=,ppid=`) — caller binding (AD-2). The JSON-RPC transport reads the peer pid itself (`LOCAL_PEERPID`) |
| `LaunchdApi` | `MacosLaunchdApi` | `write_plist(job) -> path`, `restart(label, plist)` (bootout, then bootstrap in `gui/<uid>`; `CF601` on a failed bootstrap) — `celestia start` only |
```

In the `GitApi` row, add `remote_url(path) -> str | None` after `is_repository(path)`.

### 4.5 `designs/01-project-structure/README.md` — layout

OLD:
```
├── registry/                       # runner only: sessions.json, locks/, doorbell/, runner.sock, write-journal.txt, app-identity.json
```
NEW:
```
├── registry/                       # runner only: sessions.json, locks/, doorbell/, runner.sock, write-journal.txt, app-identity.json, health.json
```

### 4.6 Architecture `.memlog.md`

One decision line: runner socket and launchd contract (agent, autonomous run 2026-10-31): `CF207` for an unregistered caller on a non-control method; `--repo` in the plist; `registry/health.json` and `HealthProblemRepository`; one worker thread for controller calls; `LaunchdApi`; `ProcessTreeApi.ancestors` only.

## 5. Implementation Handoff

- **Scope:** Minor. The lead applies the doc edits above. Story 1.6 code already follows them.
- **Success:** the Story 1.6 tests pass; the docs name `health.json`, `--repo`, `CF207` and the one-worker-thread rule.

## 6. Addendum after review

Review of the Story 1.6 code changed the runner. The runner now answers `control.status` while a timer entry runs and allows one runner per home. It waits one interval before the first timer run, and `restart` waits for launchd to unload the old job. The edits below write that down.

### 6.1 `designs/03-ingress-api/runner-socket.md` — Address

OLD:
```
| Address | Unix socket `~/.celestia/<repo>/registry/runner.sock`, mode `0600`, created by the runner app at start |
```
NEW:
```
| Address | Unix socket `~/.celestia/<repo>/registry/runner.sock`, mode `0600`, created by the runner app at start. The path must fit in 103 bytes (macOS `sun_path`); a longer one gives `CF101` in the CLI, and the runner exits 2 |
```

### 6.2 `designs/03-ingress-api/runner-socket.md` — Concurrency and one runner per home

OLD:
```
| Concurrency | One event loop reads and writes the socket; every controller call, from the socket or a timer, runs on one worker thread, so the stores are used from one thread and a state commit sees no write mid-way. A call waits while a loop entry runs; privileged actions run one at a time (AD-16) |
```
NEW:
```
| Concurrency | One event loop reads and writes the socket; every controller call, from the socket or a timer, runs on one worker thread, so the stores are used from one thread and a state commit sees no write mid-way. A call waits while a loop entry runs, except a read-only method (`control.status`), which reads files only and runs beside it. Every timer runs first one interval after start, so the first `control.start` never waits behind a clone. Privileged actions run one at a time (AD-16) |
| One runner | The runner holds an exclusive `flock` on `registry/runner.lock` while it serves; a second runner for the same home logs the reason and exits 1, and never removes the live socket |
```

### 6.3 `designs/01-project-structure/README.md` — layout

OLD:
```
├── registry/                       # runner only: sessions.json, locks/, doorbell/, runner.sock, write-journal.txt, app-identity.json, health.json
```
NEW:
```
├── registry/                       # runner only: sessions.json, locks/, doorbell/, runner.sock, runner.lock, write-journal.txt, app-identity.json, health.json
```

### 6.4 `designs/01-project-structure/shared-domain.md` — `FactoryHome`

OLD:
```
| `FactoryHome` | `~/.celestia/<repo>/` and every runner path under it: `socket`, `sessions_file`, `health_file`, `write_journal`, `logs`, `gate`, `state_worktree`, `factory_root` (= `gate/state/.factory`) |
```
NEW:
```
| `FactoryHome` | `~/.celestia/<repo>/` and every runner path under it: `socket`, `runner_lock`, `sessions_file`, `health_file`, `write_journal`, `logs`, `gate`, `state_worktree`, `factory_root` (= `gate/state/.factory`); `socket_path_fits` (at most 103 bytes) |
```

### 6.5 `designs/01-project-structure/shared-domain.md` — `HealthProblemRepository`

OLD:
```
A timer entry that fails 3 runs in a row opens `timer:<entry>`; its next good run closes it. Invalid config at runner start opens `config` |
```
NEW:
```
A timer entry that fails 3 runs in a row opens `timer:<entry>`; any good run closes it, also one left by an earlier runner, and runner start closes `timer:*` problems of entries it does not run. Invalid config at runner start opens `config`; valid config closes it. A corrupt file is logged and rewritten empty. A write error is logged and never stops a timer |
```

### 6.6 `designs/01-project-structure/shared-domain.md` — `LaunchdApi`

OLD:
```
`restart(label, plist)` (bootout, then bootstrap in `gui/<uid>`; `CF601` on a failed bootstrap) — `celestia start` only |
```
NEW:
```
`restart(label, plist)` (bootout, wait up to 5 s until `launchctl print` no longer finds the job, then bootstrap in `gui/<uid>`; `CF601` on a failed or hung `launchctl`) — `celestia start` only |
```

### 6.7 `designs/04-egress-api/macos-host.md` — launchd

OLD:
```
(first `launchctl bootout gui/<uid>/<label>`, whose failure is ignored, so a changed plist takes effect);
```
NEW:
```
(first `launchctl bootout gui/<uid>/<label>`, whose failure is ignored, so a changed plist takes effect, then up to 5 s until `launchctl print gui/<uid>/<label>` fails, because a bootstrap right after a bootout fails with "Bootstrap failed: 5"). The launchd job is built only on this path, so a running runner needs neither `uv` nor the `origin` remote, and the CLI sends `blueprint_path` as an absolute path;
```

### 6.8 `designs/01-project-structure/modules.md` — `PrepareStateUseCase`

OLD:
```
| `PrepareStateUseCase` | runner start |
```
NEW:
```
| `PrepareStateUseCase` | timer `loop`, before `CommitStateUseCase` (a no-op once `gate/state/` exists; the first loop runs one minute after start) |
```

### 6.9 Architecture `.memlog.md`

One decision line for this addendum.
