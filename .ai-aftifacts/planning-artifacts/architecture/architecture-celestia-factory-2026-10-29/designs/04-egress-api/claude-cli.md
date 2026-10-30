# Calls — `claude` CLI

Port: `ClaudeCliApi`, implementation `ClaudeCliProcessApi`. Binary: the Factory-owned install
`~/.celestia/tools/claude/<claude_code_version>/claude` (AD-22), never the User's. Owner reference:
https://code.claude.com/docs. Version pinned to `2.1.308`; the upgrade smoke test guards every change (R18, R61).

## Launch and resume (`LaunchSessionCommand`, AD-1, AD-17)

One function builds both. The runner starts it inside the Agent's tmux window ([`tmux.md`](tmux.md)) through the lock
wrapper:

```text
factory-exec <session-id> -- \
  <claude> [--session-id <id> | --resume <id>] \
  --name <display name> \
  --settings <runtime>/settings/<role>.json \
  --setting-sources project \
  --strict-mcp-config \
  --permission-mode <mode from settings> \
  --model <profile.model> --effort <profile.effort> --autocompact <profile.autocompact_window> \
  "<first prompt: Role skill name + boot order>"
```

| Argument | Source in the Factory | Rule |
| --- | --- | --- |
| `--session-id` / `--resume` | registry: new UUID for a start; the saved id for a resume | never both; refuse when `claude agents --json` lists a live process with that id (AD-1) |
| `--name` | active Term Set display name | unique among live sessions (`CF603`) |
| `--settings` | locked deploy, per Role ([`../05-claude-code-integration/README.md`](../05-claude-code-integration/README.md)) | pins hooks, permissions, marker, status line |
| `--strict-mcp-config` with no `--mcp-config` | fixed | no MCP server at all (D20) |
| Profile flags | `profiles/<role>.toml` | equal on start and resume |
| env | `CLAUDE_CONFIG_DIR`, `FACTORY_*`, `PATH`, login env ([`../01-project-structure/configuration.md`](../01-project-structure/configuration.md)) | set by the tmux window command |
| cwd | the Agent's worktree (AD-8) | Dev Agent: the Story worktree |

Pre-trust: before the first start in a folder, the runner sets `projects["<abs cwd>"].hasTrustDialogAccepted = true`
in `<CLAUDE_CONFIG_DIR>/.claude.json` `[ASSUMPTION]` (key name checked by the smoke test, DQ-2).

## Status (`RefreshSessionStatusUseCase`, every tick)

`<claude> agents --json` (about 0.19 s, R28). Fields read:

| Field | Use |
| --- | --- |
| `pid` | match to the registry (never by `name`) |
| `sessionId` | refuse a second live process of one id |
| `status` | `idle` → may wake; `busy` → leave; `waiting` → mark the Agent `blocked`, never wake |
| `cwd`, `name`, `startedAt` | logs only |

Entries of sessions the runner did not start (the User's own) are ignored.

## Other calls

| Call | Command | Called by | Reads |
| --- | --- | --- | --- |
| Version check | `~/.celestia/tools/claude/<pin>/claude --version`, 10 s timeout | `StartFactoryUseCase`, before every launch | first word must equal the pin; a missing binary, a failure or a timeout also gives `CF605` |
| Smoke test | `celestia smoke-test` runs `tools/smoke_wake.py` and the guard tests against a scratch session | upgrade, `control.start` on a new version | pass or fail (`CF606`) |
| Transcript slice | reads `<CLAUDE_CONFIG_DIR>/projects/<cwd-slug>/<session>.jsonl` as a file | `ReadSessionLogUseCase` | `timestamp`, `type`, `compact_boundary` (AD-5) |

## Answer handling

| Answer | The runner does |
| --- | --- |
| Process exits within 10 s of launch | Reads the window's last lines; `crash`; retries once, then a `health.digest` problem and the DM is told |
| `claude agents --json` fails or times out (2 s) | Keeps the last known status for one tick; two failures in a row → `health.digest` problem |
| Login expired (`Login expired · Please run /login` in the pane) | Pauses the Factory and opens an Escalation for the User: run `/login` in the Factory config (R29, R76) |
