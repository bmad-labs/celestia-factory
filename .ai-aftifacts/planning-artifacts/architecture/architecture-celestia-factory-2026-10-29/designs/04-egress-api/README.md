# 04 — Egress API

What the Factory calls. The runner makes every outside call; Agents only run their own tools in `Bash` (git in their
worktree, `gh` reads, the app under test).

| Target | Doc | Protocol file | Port (implementation) | Caller |
| --- | --- | --- | --- | --- |
| GitHub (`gh` CLI) | [`github.md`](github.md) | — (every command checked against the installed `gh` by `tools/check_gh.py`) | `GitHubApi` (`GitHubGhApi`) | runner |
| git | [`git.md`](git.md) | — (argv contracts) | `GitApi` (`GitCliApi`) | runner |
| `claude` CLI | [`claude-cli.md`](claude-cli.md) | — | `ClaudeCliApi` (`ClaudeCliProcessApi`) | runner |
| tmux | [`tmux.md`](tmux.md) | — | `TmuxApi` (`TmuxCliApi`) | runner |
| macOS host: launchd, keychain, power, processes | [`macos-host.md`](macos-host.md) | — | `KeychainApi`, `PowerApi`, `ProcessTreeApi` | runner, `celestia` CLI |
| Product app under test | [`app-under-test.md`](app-under-test.md) | — | none: the App Validator runs it | App Validator |
| Anthropic API | [`../05-claude-code-integration/README.md`](../05-claude-code-integration/README.md) | — | none: Claude Code owns it | Agent sessions |

## Failure rules per target

| Target | Rule |
| --- | --- |
| GitHub | Look up the outside-action key before every write; retry is safe. `401` renews the token once. Rate limits wait. `409` on merge is `stale-base` (`CF402`) |
| git | Never delete work: a broken worktree moves to `work/.trash/`. A rejected push is `CF503` |
| `claude` | A crash restarts once; a second crash is a health problem for the DM. An expired login pauses the Factory and asks the User |
| tmux | A missing window is resumed at once; `send-keys` only behind its four gates |
| macOS | A missing keychain item refuses the start (`CF604`); on battery, one warning |
| App under test | The App Validator retries once, then asks its Lab for help |

## Open items

DQ-1 (check-run name `factory/graded`) and DQ-2 (pre-trust key) are in the canon's Open items
([`../README.md`](../README.md)). Spine research still open for these targets: R68 (App on a user-owned board), R74
(App check pinned as required), R76 (long-lived login).
