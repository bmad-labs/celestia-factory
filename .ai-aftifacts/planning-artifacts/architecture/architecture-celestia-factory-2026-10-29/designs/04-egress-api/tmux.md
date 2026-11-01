# Calls — tmux

Port: `TmuxApi`, implementation `TmuxCliApi`. One private server `-L celestia`, one session `factory`, one window per
Agent named by its display name (AD-1, R24). Version `>= 3.6b`.

| Operation | Command (argv) | Called by | Reads |
| --- | --- | --- | --- |
| Start server and session | `tmux -L celestia new-session -d -s factory -n runner-log` | `StartFactoryUseCase` | exit code |
| New Agent window | `tmux -L celestia new-window -d -P -F '#{window_id} #{pane_pid}' -t factory: -n <display name> -c <cwd> <launch argv>` | `LaunchSessionCommand` | window id, pane pid (= claude pid); other output: `CF999` |
| List windows | `tmux -L celestia list-windows -t factory -F '#{window_id} #{pane_pid} #{pane_dead}'`; tmux's own "no server running" or "can't find session"/"no such session" answers mean `[]` | `RefreshSessionStatusUseCase` | a missing window (`window-closed`) or `pane_dead: 1` (`crash`); any other failure raises `CF999`. `#{window_name}` is dropped because the parser splits one line on whitespace and needs exactly three fields |
| User activity | `tmux -L celestia list-clients -F '#{client_activity} #{client_control_mode}'` | `WakeAgentCommand` (`send-keys` gate) | last key press time of a human client |
| Pane mode | `tmux -L celestia display -p -t <window> '#{pane_in_mode}'` | `WakeAgentCommand` | `1` = the User scrolls: no `send-keys` |
| Draft check | `tmux -L celestia capture-pane -p -e -t <window> -S -3` | `WakeAgentCommand` | text after the prompt marker (ignore the grey hint, R27) |
| Crash tail | `tmux -L celestia capture-pane -p -t <window> -S -20` | `RefreshSessionStatusUseCase`, before the dead window goes | the last 20 lines, kept in health problem `claude-agents` and never in a committed record |
| Doorbell by keys | `tmux -L celestia send-keys -t <window> -l '<doorbell line>'` then `send-keys -t <window> Enter` | `WakeAgentCommand`, step 3 only | exit code |
| Compact by keys | `tmux -L celestia send-keys -t <window> -l '/compact <focus note>'` then `send-keys -t <window> Enter`, same gates | `CompactSessionUseCase`, when the socket line did not start a compaction (R83) | a `PreCompact` report with `trigger: manual` within 30 s |
| Stop window | `tmux -L celestia kill-window -t <window>` after the session ended, or after a launch that failed once its window opened | `StopSessionCommand`, `LaunchSessionCommand` | exit code |
| End session | `tmux -L celestia kill-session -t factory` after the last stop step ended | `AdvanceStopUseCase` | exit code; a server that is already gone is not a failure |

`client_control_mode` is read but is not a gate input: the User's iTerm2 view attaches with `-CC` and so is a
control client. The gate uses the latest `client_activity` across every client.

The tmux binary is looked up once on the User's login PATH; launchd gives the runner a bare one. Every tmux call has a 10 s timeout. A start runs has-session -t factory first and makes the session only when it fails.

The User watches with `tmux -L celestia -CC attach -d -t factory` in iTerm2; `celestia start` and `celestia open` open that
view (D26, [`macos-host.md`](macos-host.md)). The runner never attaches.

## Answer handling

| Answer | The runner does |
| --- | --- |
| `no server running` | Starts the server and session, then resumes every Agent (`window-closed`) |
| window missing | The User closed it: resume that session at once (AD-1) |
| `send-keys` gate fails (activity in the last 5 min, scroll mode, draft, `hold`) | Skips step 3; goes to step 4 (resume) only for a session that stays idle with waiting work for 10 minutes `[ASSUMPTION]` |
