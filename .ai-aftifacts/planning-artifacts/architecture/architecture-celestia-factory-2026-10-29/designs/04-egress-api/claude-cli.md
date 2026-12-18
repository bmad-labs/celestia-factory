# Calls — `claude` CLI

Port: `ClaudeCliApi`, implementation `ClaudeCliProcessApi`. Binary: the Factory-owned install
`~/.celestia/tools/claude/<claude_code_version>/claude` (AD-22), never the User's. Owner reference:
https://code.claude.com/docs. Version pinned to `2.1.308`; the upgrade smoke test guards every change (R18, R61).

## Launch and resume (`LaunchSessionCommand`, AD-1, AD-17)

One function builds both. The runner starts it inside the Agent's tmux window ([`tmux.md`](tmux.md)) through the lock
wrapper:

```text
<python> <runtime>/celestia/apps/factory_exec.py <session-id> <env-file> -- \
  <claude> [--session-id <id> | --resume <id>] \
  --name <display name> \
  --settings ~/.celestia/<repo>/settings/<agent-id>.json \
  --setting-sources project \
  --strict-mcp-config \
  --disallowedTools AskUserQuestion \
  --permission-mode <mode from settings> \
  --model <profile.model> --effort <profile.effort> --autocompact <profile.autocompact_window> \
  "<first prompt: Role skill name + boot order>"
```

| Argument | Source in the Factory | Rule |
| --- | --- | --- |
| `--session-id` / `--resume` | registry: new UUID for a start; the saved id for a resume | never both; refuse when `claude agents --json` lists a live process with that id (AD-1) |
| `--name` | active Term Set display name | unique among live sessions (`CF603`) |
| `--settings` | rendered at each launch from the Role template into `~/.celestia/<repo>/settings/<agent-id>.json`, mode `0600` ([`../05-claude-code-integration/README.md`](../05-claude-code-integration/README.md)) | pins hooks, permissions, marker, status line; a broken pin refuses with `CF608` |
| `--strict-mcp-config` with no `--mcp-config` | fixed | no MCP server at all (D20) |
| `--disallowedTools AskUserQuestion` | fixed, every Role and every launch | a bare tool name removes the tool from Claude's context, so no Agent can ask the User in its pane; the User is reached only through an Escalation on GitHub (AD-26). The `PreToolUse` `CF208` deny stays as a second net. A settings `permissions.deny` rule is not used: the vendored settings schema refuses that tool name |
| Profile flags | `profiles/<role>.toml` | equal on start and resume |
| `--model` value | `profiles/<role>.toml`, mapped by the User's `env` in `~/.claude/settings.json` | a family alias (`ANTHROPIC_DEFAULT_OPUS_MODEL`, `…SONNET…`, `…HAIKU…`) replaces the Profile id, so a proxy's model name reaches the argv and `session.started` holds the same value |
| env | `CLAUDE_CONFIG_DIR`, `FACTORY_*`, `PATH`, login env ([`../01-project-structure/configuration.md`](../01-project-structure/configuration.md)) | set by the tmux window command |
| cwd | the Agent's worktree (AD-8) | Dev Agent: the Story worktree |

`factory_exec.py` reads and deletes `<env-file>` (`registry/env/<session-id>.env`, a JSON object, mode `0600`, so no
env value shows in `ps`), holds `flock` on `registry/locks/<session-id>.lock` (home from the file's `FACTORY_HOME`),
keeps the descriptor across `os.execve`, and replaces itself with `claude` under the window's env with the file's laid
over it, so the tmux pane pid is the `claude` pid. A held lock: exit 3; a bad file or a command that cannot run: exit 2.
Before a launch the runner refuses with `CF602` when the lock is held or `claude agents --json` lists a live process
(an entry with `pid`) with that `sessionId`, and with `CF603` when a live entry has the display name as `name` and
another `sessionId`. `claude agents --json` failing or passing 2 s refuses the launch (`CF999`). The call runs with
`CLAUDE_CONFIG_DIR` = the Factory config folder. Until Story 1.17, `runtime_sha` is `origin/main` of `work/`; it is
read before the window opens. When the registry save or the `session.started` append fails after the window opened,
the runner kills that window and passes the error on. At start, a registered session counts as live when `claude agents`
lists it or its lock is held; a registered session that is not live is resumed only when its transcript file exists,
else a new session starts. A start refusal after some launches names the Agents already running. The start pre-trusts
the five shared folders in one write of `.claude.json`; a file that does not parse twice in a row, or is not an
object, refuses with `CF999` naming it.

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
| Auth status | `<claude> auth status --json`, 10 s timeout, `CLAUDE_CONFIG_DIR` = the Factory config folder | `LoginCoordinator`, `ReadAuthStatusUseCase`, before every launch | `loggedIn` (bool, required), `authMethod` (string) |
| Auth login | `<claude> auth login` on a PTY, same config folder; one child at a time; the first `https://claude.com/cai/oauth/authorize` line is the URL; the code goes to its stdin | `LoginCoordinator` (`control.login start`, `code`) | the URL line; exit when the credential is saved or refused |
| Transcript slice | reads `<CLAUDE_CONFIG_DIR>/projects/<cwd-slug>/<session>.jsonl` as a file | `ReadSessionLogUseCase` | `timestamp`, `type`, `compact_boundary` (AD-5) |

## Answer handling

| Answer | The runner does |
| --- | --- |
| Process exits within 10 s of launch | `crash`; retries once, then opens health problem `claude-agents` and does not resume it again |
| A session ends after 10 s | `window-closed` or `crash`, resumed with no health problem, and the Agent's retry budget starts again |
| `claude agents --json` fails or times out (2 s) | Keeps the last known status for one tick; two failures in a row → health problem `claude-agents`; the next good call closes it |
| Login expired (`Login expired · Please run /login` in the pane) | Pauses the Factory and opens an Escalation for the User: run `/login` in the Factory config (R29, R76) |
