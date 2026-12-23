# User control — `factory` skill and `celestia` CLI

The User controls the Factory from their own Claude Code with the `factory` skill (FR-1, FR-2). The skill runs the
`celestia` CLI; the CLI calls the runner control socket. The User never types the CLI, but may. Agents use the same CLI for their own commands ([`agent-commands.md`](agent-commands.md)); a call from outside any session may use only these User commands.

| User says (skill) | CLI | Socket method | Requirements |
| --- | --- | --- | --- |
| "start the factory", or "start the factory on `<blueprint>`" | `celestia start [blueprint path]`; without a path the check reads `factory.toml` `[layout]` | `control.start` | FR-1 |
| "open the factory" | `celestia open` | none: opens the iTerm2 view (D26); a refused or failed open answers `CF613` with one sentence, no AppleScript text, and exit 1, while a missing app, a missing session or the settings pair keeps the printed attach command and exit 0 | FR-2 |
| "factory status" | `celestia status` | `control.status` | FR-2 |
| "pause the factory" | `celestia pause` | `control.pause` | FR-2 |
| "resume the factory" | `celestia resume` | `control.resume` | FR-2 |
| "stop the factory" | `celestia stop` | `control.stop` | FR-2, FR-36 |
| "hold `<agent>`" / "release `<agent>`" / "clear the draft on `<agent>`" | `celestia hold <agent id or display name> [--off] [--clear-draft]` | `control.hold` | AD-12, RD-2 |
| — (install and upgrades) | `celestia install-check` | none: checks `uv`, `tmux`, `git`, `gh`, `claude` against the Stack minimums; a missing or too-old tool fails with `CF607` | AD-22 |
| — (upgrades) | `celestia smoke-test` | none: runs the wake, guard and upgrade smoke tests (R18, R61) | AD-22 |
| — (before the first start) | `celestia auth` | none: reads `claude auth status --json` in the Factory config folder, and no `registry/login.json` (FR-44) | FR-44 |

## CLI rules

| Item | Rule |
| --- | --- |
| Runner not running | `celestia start` writes the launchd plist, bootstraps the runner, waits up to 10 s for the socket, then sends `control.start`. `celestia auth` answers from `claude auth status --json` in the Factory config folder: exit 0 when signed in, `CF612` when not. `celestia status` answers `stopped` with exit 0 when the socket refuses and launchd does not know the job (only `launchctl print` exit 113 is "not loaded"; any other launchctl failure keeps `CF601`). Every other command prints "the Factory runner is not running" and exits 1 |
| Output | Plain-words `summary` by default (the skill shows it as is); `--json` prints the [`_response.schema.json`](_response.schema.json) object |
| Exit codes | `0` ok, `2` invalid, `3` refused, `1` failed ([`../01-project-structure/error-codes.md`](../01-project-structure/error-codes.md) Status mapping) |
| Watching (D26) | After `control.start` answers and the tmux session `factory` exists, `celestia start` opens the view: `osascript <file>` with a tell block for `sh -lc 'tmux -L celestia -CC attach -d -t factory'` (D11: written to a file, never `-e`). The login shell is required: iTerm2 runs a bare `command` without a tty, so the tmux control client would exit at once. The session holds two windows, shown as two tabs when `OpenTmuxWindowsIn` is `2` and `AutoHideTmuxClientSession` is on — `Factory` with one pane per shared Agent, `Labs` with one pane per Lab Agent and a placeholder pane while no Lab runs. With that pair not set, the view may show more than one window or an extra tab, and the CLI prints both settings and the attach command and still exits 0. `celestia open` runs the same step alone, and opens nothing only when an iTerm2 window and a tmux control client are both present; an unrelated iTerm2 window or a client left after the app quit opens the view. The window probe asks `System Events`; the first probe waits the `osascript` 60 s for the grant (a dialog is not a 2 s event), later probes 2 s, and an unanswered probe opens the view rather than answer "already open". After an open the CLI waits up to the session wait for the client, so a second open adds no window. A tmux fault while the view is judged answers the same one sentence instead of failing `start`. `-d` detaches an older view. Skipped when `open_iterm_on_start = false`; without iTerm2 (no `/Applications/iTerm.app`) the CLI prints the attach command and exits 0. When macOS refuses the automation (`osascript` fails or times out), `celestia open` answers `CF613` and exits 1; `celestia start` answers `CF000`, keeps its `Started.` result and data, adds `CF613: ` and the same one sentence, and exits 0 |
| First run | macOS asks once to let the calling app (Terminal, iTerm2 or Claude Code's shell) control iTerm2, and once to let it read `System Events` for the window probe; the first probe waits the 60 s `osascript` bound for that answer, and the User allows both |

## Example

```text
> factory status
Running. 2 Stories building, 1 in review. Budget used today: 39 %. No question for you.

> start the factory on .ai-aftifacts/planning-artifacts
Started. The PO is reading the Blueprint. Opened the Factory view in iTerm2 (Factory and Labs tabs).
```
