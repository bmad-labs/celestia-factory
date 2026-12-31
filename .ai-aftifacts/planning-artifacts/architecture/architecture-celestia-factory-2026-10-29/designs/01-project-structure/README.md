# 01 — Project Structure

Celestia Factory is one Python 3.14 package, `celestia`, built in **Clean Architecture + Modular** style after the
team guide [`clean-architecture-nestjs.md`](../../../../../../.knowledge-base/technical/application-design/clean-architecture-nestjs.md)
(D18). The guide's layers, folders and rules are kept 1:1; only the NestJS mechanics are replaced by plain Python.

```
Frameworks & Drivers   →   Interface Adapters   →   Application Business Rules   →   Enterprise Business Rules
(Unix socket server,       (one controller per       (use cases, commands,            (shared/domain: entities,
 timers, hook stdin,        module, presenters,       in-process events)                value objects, enums,
 subprocess, files)         request/response models)                                    repository + API interfaces)
```

Dependency rules (guide §1.7):

1. `shared/domain/` imports the standard library only: no HTTP client, no subprocess, no file I/O.
2. A use case depends on domain entities, repository interfaces, API interfaces and the command bus only. Never on an
   implementation, a transport or a controller.
3. Commands sit at the same layer as use cases. They carry cross-module calls and logic shared by several use cases.
4. A controller depends on use cases only.
5. Real implementations are wired in the infrastructure modules (`shared/files/`, `shared/api/`) and composed by the
   process app in `apps/`. Business modules hold no wiring.

| File | Holds |
| --- | --- |
| [`modules.md`](modules.md) | Each business module: controller entries, use cases, commands owned and sent, events, records written |
| [`shared-domain.md`](shared-domain.md) | `shared/domain/`: entities, value objects, rules, enums, repository and API interfaces with their implementations |
| [`error-codes.md`](error-codes.md) | Every `CF<NNN>` code and the response shape (`utils/`) |
| [`configuration.md`](configuration.md) | Every config file, key, environment variable and tuned number (`shared/config/`) |

## Source tree — the `celestia-factory` repo

```
celestia-factory/
├── package.json                         # npm package; bin: celestia-factory → installer
├── installer/                           # Node 26: npx celestia-factory install (checks tools, copies files)
├── runtime/                             # → <product>/.factory-runtime/ (Protected)
│   ├── VERSION
│   ├── celestia/                        # the one Python package (guide §2.1 "src/")
│   │   ├── modules/                     # business modules (modules.md)
│   │   │   └── {module}/
│   │   │       ├── usecases/            # one class per use case; __init__.py exports only `USE_CASES`
│   │   │       ├── commands/            # commands this module HANDLES; __init__.py exports only `COMMAND_HANDLERS`
│   │   │       │   └── handlers/
│   │   │       ├── events/              # in-process events; __init__.py exports only `EVENT_HANDLERS`
│   │   │       │   └── handlers/
│   │   │       ├── models/
│   │   │       │   ├── requests/        # request models (validated input)
│   │   │       │   ├── responses/       # response models (mutations)
│   │   │       │   └── presenters/      # presenters (reads, command results)
│   │   │       ├── {module}_controller.py   # ONE controller: every transport entry of the module
│   │   │       └── {module}_module.py       # registration: controller, USE_CASES, COMMAND_HANDLERS, EVENT_HANDLERS
│   │   ├── shared/
│   │   │   ├── domain/
│   │   │   │   ├── entities/            # Story, Run, Session, Lab, HelpRequest, Escalation, Verdict, Grade, Record
│   │   │   │   ├── types/               # value objects: AgentId, StoryId, Sha, RequestId, OutsideActionKey, Money
│   │   │   │   ├── rules/               # pure decisions: pr_grade, risk_flags, can_claim, protected_path, …   NEW
│   │   │   │   ├── repositories/        # repository interfaces (records, snapshots, registry, transcripts)
│   │   │   │   ├── apis/                # external API interfaces (GitHub, git, claude, tmux, macOS, runner, …)
│   │   │   │   ├── enums/
│   │   │   │   └── constants/           # spine timings and caps (configuration.md)
│   │   │   ├── common/
│   │   │   │   ├── models/seedwork/     # Result, Record base, Command base, Event base
│   │   │   │   └── utils/
│   │   │   ├── bus/                     # in-process CommandBus and EventBus (replaces @nestjs/cqrs)   NEW
│   │   │   ├── config/                  # config schema + typed config service, validated at boot
│   │   │   ├── files/                   # infrastructure: repository implementations (JSONL under flock, snapshots)
│   │   │   │   └── repositories/
│   │   │   ├── api/
│   │   │   │   └── impl/                # API implementations: github_http, git_cli, claude_cli, tmux_cli, …
│   │   │   ├── transports/              # drivers that route into module controllers   NEW
│   │   │   │   ├── rpc/                 # Unix-socket JSON-RPC 2.0 server; resolves the caller by peer process tree
│   │   │   │   ├── timers/              # tick 5 s, loop 60 s, token 55 min
│   │   │   │   ├── hooks/               # hook stdin JSON → controller → stdout JSON / exit code
│   │   │   │   └── cli/                 # celestia CLI: User commands and Agent commands → one JSON-RPC call each
│   │   │   └── logger/
│   │   ├── utils/                       # response.py (status, code, message, data), error_codes.py, safe handlers
│   │   └── apps/                        # one composition root per process (guide's main + app.module)   NEW
│   │       ├── runner_app.py
│   │       ├── hook_app.py
│   │       ├── statusline_app.py
│   │       ├── quality_app.py           # Quality Contract I/O in CI (Story 5.1)
│   │       └── cli_app.py
│   ├── settings/                        # --settings templates per Role (hooks, permissions, env, pins)
│   ├── sandbox/                         # [POST-MVP] sandbox profiles per Role; empty in the MVP
│   └── config/                          # defaults: factory.toml, quality.toml, profiles/, term-sets/
├── skills/                              # → <product>/.claude/skills/ (Protected)
│   ├── factory/                         # User skill: start, status, pause, resume, stop, hold
│   └── factory-<role>/                  # 7 Role skills (canon Identifiers)
├── bmad-custom/                         # → <product>/_bmad/custom/: bmad-build-auto.toml, bmad-retrospective.toml
├── workflows/                           # → <product>/.github/workflows/: factory-quality.yml
└── tests/                               # e2e/ against a scratch repo; smoke/ (wake, guards, upgrade)
```

Unit tests sit next to the code as `test_<name>.py` (guide §6.1). Each app starts with
`uv run --no-project <runtime>/celestia/apps/<app>.py`; each app declares its third-party dependencies inline
(PEP 723). Only `shared/transports/` and `shared/api/impl/` import third-party code.

### Delta vs the guide

| Guide (NestJS) | Here (Python) | Why |
| --- | --- | --- |
| `@nestjs/cqrs` `CommandBus`, `EventBus` | `shared/bus/` | Same contract, no framework |
| NestJS DI tokens, `@Global()` infra modules | `apps/<app>.py` builds the implementations and passes them to constructors | One composition root per process |
| One `main.ts` + `app.module.ts` | Five apps in `apps/` | The Factory runs as five processes (canon Processes table) |
| Controllers via `@Post`, `@EventPattern`, `@GrpcMethod` | Controller methods registered on `shared/transports/` (JSON-RPC method, timer, hook event, status line) | Our transports; still one controller per module (guide §7.6) |
| `shared/mongo/`, `shared/postgres/` | `shared/files/` | The store is JSONL and snapshot files on `factory/state` (AD-4, AD-5) |
| Domain events auto-published to Kafka by `shared/event/` | Not used. Blackboard records are written through `RecordRepository` before the use case returns | A record is the state; it must be durable before the tool answers (AD-5). In-process events stay as the guide says |
| `shared/domain/` has no rules folder | `shared/domain/rules/` | Grades and guards are pure decisions shared by several modules |
| `index.ts` exports one array | `__init__.py` exports one list (`USE_CASES`, `COMMAND_HANDLERS`, `EVENT_HANDLERS`) | Guide §7.4 |
| File names `{action}.usecase.ts` | `{action}_usecase.py`, `{action}_command.py`, `{action}_handler.py`, `{name}_presenter.py` | Python module names |

## Layout on the User's Mac

The runner owns every path below; the canon's Endpoints table names the ones other parts touch.

```
<product repo>/                     # the User's checkout: never used by the Factory (AD-8)
~/.celestia/tools/claude/<version>/ # Factory-owned Claude Code install (AD-22)
~/.celestia/bin/celestia-guard      # project SessionStart guard, shared by every repo (05 hooks.md)
~/.celestia/<repo>/
├── runtime/<sha>/                  # locked deploy of .factory-runtime/ at a main SHA
├── bin/                            # shims on Agents' PATH: celestia, celestia-hook, celestia-statusline, gh read wrapper
├── registry/                       # runner only: sessions.json, locks/, env/, doorbell/, runner.sock, runner.lock, write-journal.txt, app-identity.json, health.json, stop.json, meter.json, runtime.json, runner-starts, runtime-good, runtime-returned, epic-restart.json, wiki-lint.json, wiki-publish.json, login.json
├── secrets/                        # app-token (renewed every 55 min), app env for the app under test
├── spool/hooks.jsonl               # hook reports while the runner is down (D13)
├── meter/<session_id>.json         # status-line readings
├── logs/                           # runner logs
├── gate/                           # runner clone: state/ (factory/state, holds .factory/), merge/ (plan and board read), wiki/ (Wiki publish)
├── work/                           # Agent clone: staging/, lab-<n>/{story-<id>,validator}/, <role>/
└── claude/                         # shared CLAUDE_CONFIG_DIR; skills/ → ~/.claude/skills
```

Each shared gate worktree has one owner: `gate/merge/` stays on `origin/staging` for the plan and board read, and
`gate/wiki/` holds the Wiki publish at `origin/wiki/<date>`; a refused publish resets `gate/wiki/`, never
`gate/merge/` (D17).

## Processes

| Process (container) | App | Started by | Registers modules |
| --- | --- | --- | --- |
| Runner | `apps/runner_app.py` | launchd `KeepAlive` | `auth`, `control`, `sessions`, `clocks`, `metering`, `delivery`, `publishing`, `observing`, `memory`, `knowledge`, `talk`, `help`, `story`, `github_writes`, `reading` |
| Hook | `apps/hook_app.py <event>` | Claude Code, per hook event | `guarding` |
| Status line | `apps/statusline_app.py` | Claude Code, every 30 s | `metering` (controller entry `statusline` and `WriteMeterReadingUseCase` only) |
| CLI | `apps/cli_app.py` (`celestia`) | the User's `factory` skill; Agents in `Bash` (D20) | `auth` (`auth.status` when no runner answers; `WaitForLoginCodeUseCase` for `login --clipboard`, which calls the runner socket and the clipboard port); a thin client of the runner socket for every other command, one call per command; for the User it also opens the iTerm2 view (`start`, `open`, D26) |

## Module map

| Module | Kind | App | Controller entries | Talks to |
| --- | --- | --- | --- | --- |
| `control` | business | runner | JSON-RPC `control.*` | `sessions`, `auth` by command |
| `auth` | business | runner, CLI | JSON-RPC `control.auth`, `control.login`; CLI entry `auth.status`, which reads `ClaudeAuthApi.status` and no `registry/login.json`; command `RequireLoginCommand` | API `ClaudeAuthApi`; writes `registry/login.json` |
| `sessions` | business | runner | JSON-RPC `hook.session-start`, `agent.final-save`; timers `tick`, `loop` | APIs `ClaudeCliApi`, `TmuxApi`, `MessagingApi`, `DoorbellApi` |
| `clocks` | business | runner | timers `loop`, `tick` | `sessions` by command |
| `metering` | business | runner, status line | timer `tick`; JSON-RPC `hook.stop-failure`; status line | `sessions` by command |
| `delivery` | business | runner | JSON-RPC `agent.request`, `agent.board.status`, `agent.blueprint.review`, `hook.stop`; timer `loop` | `sessions`, `metering`, `publishing` by command; APIs `GitHubApi`, `GitApi` |
| `publishing` | business | runner | timers `loop`, `token` | APIs `GitApi`, `GitHubApi`, `KeychainApi` |
| `observing` | business | runner | JSON-RPC `hook.message-sent`, `hook.alert`, `hook.pre-compact`; timer `loop` | `sessions` by command; API `GitHubApi` (watch) |
| `memory` | business | runner | JSON-RPC `agent.diary.add`, `agent.memory.*`, `agent.handover.write` | repositories only |
| `knowledge` | business | runner | JSON-RPC `agent.wiki.*`; timer `loop` | `sessions` by command |
| `talk` | business | runner | JSON-RPC `agent.channel.*`, `agent.inbox`, `agent.contacts.set` | `sessions` by command |
| `help` | business | runner | JSON-RPC `agent.help-request.*`, `agent.escalation.open`, `agent.decision.record` | `GitHubApi`; `sessions` by command |
| `story` | business | runner | JSON-RPC `agent.run.set`, `agent.holdout.result`, `agent.review.verdict`, `agent.worktree.list` | `GitHubApi`; `delivery`, `metering`, `sessions` by command |
| `github_writes` | business | runner | JSON-RPC `agent.push`, `agent.pr.open`, `agent.pr.show`, `agent.pr.close`, `agent.comment`, `agent.issue.open` | `GitHubApi`, `GitApi` |
| `reading` | business | runner | JSON-RPC `agent.records.tail`, `agent.records.search`, `agent.records.show`, `agent.session-log` | `TranscriptRepository` |
| `guarding` | business | hook | hook events `SessionStart`, `PreToolUse`, `PostToolUse`, `Stop`, `PreCompact`, `StopFailure`, `FileChanged`, `CwdChanged` | `RunnerApi`, `SpoolApi` |

Every module uses `RecordRepository` and `ClockApi` from `shared/domain/`.
