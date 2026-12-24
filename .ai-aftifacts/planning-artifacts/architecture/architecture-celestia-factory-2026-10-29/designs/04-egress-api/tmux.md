# Calls — tmux

Port: `TmuxApi`, implementation `TmuxCliApi`. One private server `-L celestia`, one session `factory`, two windows
— `Factory` and `Labs` — each holding one pane per Agent (AD-1, R24, D26). Version `>= 3.6b`.

| Operation | Command (argv) | Called by | Reads |
| --- | --- | --- | --- |
| Open an Agent pane | No session: `tmux -L celestia new-session -d -s factory -n <tab> -c <cwd> -P -F '#{pane_id} #{pane_pid}' <launch argv>`. Session, no `<tab>`: `new-window -d -P -F '#{pane_id} #{pane_pid}' -t factory: -n <tab> -c <cwd> <launch argv>`. `<tab>` exists: `split-window -d -P -F '#{pane_id} #{pane_pid}' -t factory:<tab> -c <cwd> <launch argv>`. Then `set-option -p -t <pane> @celestia-session <session_id>` (a refusal kills the new pane and answers `CF999`), `set-option -w -t factory:<tab> automatic-rename off`, `set-option -w -t factory:<tab> remain-on-exit on`, `select-layout -t factory:<tab> tiled`, and only then the placeholder drop: the runner finds the pane again by that option, so a relaunch, a crash resume or a runtime restart replaces the kept pane instead of splitting beside it (RD-5). The runner is the only writer of the option; the CLI reads it | `LaunchSessionCommand` | pane id, pane pid (= claude pid); other output: `CF999` |
| Empty tab | `tmux -L celestia new-window -d -P -F '#{pane_id} #{pane_pid}' -t factory: -n Labs -c <home> sh -c 'printf …; exec sleep 86400'` | `open_view`, before the window opens | the placeholder pane id; `open_view` sets the pane option `@celestia-placeholder 1`, and the runner finds that pane by the option and kills it when the first Lab Agent opens, since the CLI and the runner are two processes |
| List panes | `tmux -L celestia list-panes -s -t factory -F '#{pane_id} #{pane_pid} #{pane_dead}'`; tmux's own "no server running" or "can't find session"/"no such session" answers mean `[]` | `RefreshSessionStatusUseCase` | a missing pane (`window-closed`) or `pane_dead: 1` (`crash`); any other failure raises `CF999`. `#{window_name}` is dropped because the parser splits one line on whitespace and needs exactly three fields |
| Find a session's pane | `tmux -L celestia list-panes -s -t factory -F '#{pane_id} #{?@celestia-session,#{@celestia-session},-} #{pane_pid}'` | `LaunchSessionCommand`, `RefreshSessionStatusUseCase`, `StopSessionCommand` | the pane whose option equals the session id; a pane with no option (launched by an older runtime) is accepted only when its `#{pane_pid}` equals the session's recorded pid, and it takes the option on the next write. A `-` keeps one field for the empty option; no line means the pane is gone. The placeholder's `@celestia-placeholder` is a different option, so a Lab Agent never matches it |
| User activity | `tmux -L celestia list-clients -F '#{client_activity} #{client_control_mode}'` | `WakeAgentCommand` (`send-keys` gate), `open_view` | last key press time of a human client; a `1` control mode means the view is already attached |
| Pane mode | `tmux -L celestia display -p -t <pane> '#{pane_in_mode}'` | `WakeAgentCommand` | `1` = the User scrolls: no `send-keys` |
| Draft check | `tmux -L celestia capture-pane -p -e -t <pane> -S -3` | `WakeAgentCommand` | text after the prompt marker (ignore the grey hint, R27) |
| Crash tail | `tmux -L celestia capture-pane -p -t <pane> -S -20` | `RefreshSessionStatusUseCase`, before the dead window goes | the last 20 lines, kept in health problem `claude-agents` and never in a committed record |
| Doorbell by keys | `tmux -L celestia send-keys -t <pane> -l '<doorbell line>'` then `send-keys -t <pane> Enter` | `WakeAgentCommand`, step 3 only | exit code |
| Compact by keys | `tmux -L celestia send-keys -t <pane> -l '/compact <focus note>'` then `send-keys -t <pane> Enter`, same gates | `CompactSessionUseCase`, when the socket line did not start a compaction (R83) | a `PreCompact` report with `trigger: manual` within 30 s |
| Keep a pane | After a `session.ended` other than `story-end`, `epic-restart` or `lab-destroyed`, the pane's last line is `session ended <end_reason> at <time>` | `StopSessionCommand` | none; the pane keeps its scrollback so the User can read what the session did (RD-5) |
| Close a pane | `tmux -L celestia kill-pane -t <pane>` when the session finished its work (`story-end`, `epic-restart`): the recorded pane, only when its `@celestia-session` or its `#{pane_pid}` is that session's; or when the Lab is destroyed (`lab-destroyed`): every pane whose `@celestia-session` names a Lab Agent, found by that option, and an untagged pane whose `#{pane_pid}` is a registered Lab Agent's; a recorded pane id alone is never killed; or after a launch that failed once its pane opened | `DestroyLabCommand`, `AdvanceStopUseCase`, `RefreshSessionStatusUseCase`, `LaunchSessionCommand` | exit code |
| End session | `tmux -L celestia kill-session -t factory` after the last stop step ended | `AdvanceStopUseCase` | exit code; a server that is already gone is not a failure |

`client_control_mode` is read but is not a gate input: the User's iTerm2 view attaches with `-CC` and so is a
control client. The gate uses the latest `client_activity` across every client.

The tmux binary is looked up once on the User's login PATH; launchd gives the runner a bare one. Every tmux call has a 10 s timeout. The first Agent of the first tab makes the session; a later Agent of the same tab splits it, and a new tab is a new window.

The User watches with `tmux -L celestia -CC attach -d -t factory` in iTerm2; `celestia start` and `celestia open` open that
view (D26, [`macos-host.md`](macos-host.md)). The runner never attaches.

## Answer handling

| Answer | The runner does |
| --- | --- |
| `no server running` | Starts the server and session, then resumes every Agent (`window-closed`) |
| window missing | The User closed it: resume that session at once (AD-1) |
| `send-keys` gate fails (activity in the last 5 min, scroll mode, draft, `hold`) | Skips step 3; goes to step 4 (resume) only for a session that stays idle with waiting work for 10 minutes `[ASSUMPTION]` |
