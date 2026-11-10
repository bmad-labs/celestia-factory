# Sprint change proposal — the iTerm2 view is two tabs, and the view opens through a shell

Date: 2026-11-10
Owner Story: Story 1.22 (to be recorded in `epics.md`)
Status: approved and applied 2026-11-10 — the User approved clauses 1 to 4 in the session, and the edits are in
`designs/README.md` (D26), `designs/04-egress-api/tmux.md` and `designs/03-ingress-api/user-control.md`

## Why

Two defects and one direction change came out of the live demo on `factory-lab`:

1. **The view never opened.** `MacosItermApi.open_window` ran `tmux -L celestia -CC attach -d -t factory` as
   a bare AppleScript `command`. iTerm2 runs that command without a tty, so the tmux control client exits at
   once and its window closes. `celestia start` still printed "Opened the Factory view", because `osascript`
   returned 0. Every earlier UAT ran headless, so nobody saw it.
2. **The view is now two tabs, not one tab per Agent.** The User's direction: one tab for the five shared
   Agents, one for the Agents of every Lab, with the Agents shown as split panes inside their tab. A tab is
   a tmux window and an Agent is a pane.
3. **A second `celestia open` opened a second window**, because the CLI never asked whether a view was
   already attached.

## Clauses

### C1 — D26, the view shape

`designs/README.md:237` (D26). OLD:

> `celestia start` opens the Factory view itself: after the tmux session is up, it tells iTerm2 (AppleScript)
> to open a window running `tmux -L celestia -CC attach -d -t factory`, so each Agent window is a tab.

NEW:

> `celestia start` opens the Factory view itself: after the tmux session is up, it tells iTerm2
> (AppleScript) to open a window running `tmux -L celestia -CC attach -d -t factory` **through a login shell**,
> so the control client gets the tty that a bare AppleScript `command` lacks. The session holds **two
> windows, which iTerm2 shows as two tabs**: `Factory` with one pane per shared Agent, and `Labs` with one
> pane per Lab Agent. An empty `Labs` tab holds one placeholder pane that says so, and the first Lab Agent
> replaces it. A view already attached is left alone, so `celestia open` never leaves a second window.

### C2 — `designs/04-egress-api/tmux.md`, the calls table

Line 3-4. OLD:

> one window per Agent named by its display name (AD-1, R24)

NEW:

> one window per tab — `Factory` and `Labs` — with one pane per Agent (AD-1, R24, D26)

Rows. OLD:

| Start server and session | `tmux -L celestia new-session -d -s factory -n runner-log` |
| New Agent window | `tmux ... new-window ... -t factory: -n <display name> ...` |
| List windows | `tmux ... list-windows -t factory -F '#{window_id} #{pane_pid} #{pane_dead}'` |

NEW:

| Open an Agent pane | `tmux ... new-session -d -s factory -n <tab> ...` when no session runs; `new-window ... -n <tab>` when the tab is absent; `split-window ... -t factory:<tab>` when it exists. Then `set-option -w automatic-rename off` and `select-layout tiled` |
| Empty tab | `tmux ... new-window -d -P -F '#{pane_id} #{pane_pid}' -t factory: -n <tab> sh -c 'printf …; exec sleep 86400'` |
| List panes | `tmux ... list-panes -s -t factory -F '#{pane_id} #{pane_pid} #{pane_dead}'` |
| Close a pane | `tmux ... kill-pane -t <pane>` |
| View attached? | `tmux ... list-clients -F '#{client_activity} #{client_control_mode}'`; a `1` means a control client is attached |

The other rows keep their command and change only their target: a pane id (`%3`) replaces a window id (`@3`).

### C3 — `designs/03-ingress-api/user-control.md:25`, the view row

OLD:

> iTerm2 shows each Agent's tmux window as a tab.

NEW:

> iTerm2 shows the session's two windows as two tabs, each split into one pane per Agent. iTerm2's own
> setting **open tmux windows as tabs** must be on; otherwise it opens each tmux window in its own window.

### C4 — `designs/03-ingress-api/user-control.md:35`, the example summary

OLD:

> Started. The PO is reading the Blueprint. Opened the Factory view in iTerm2 (one tab per Agent).

NEW:

> Started. The PO is reading the Blueprint. Opened the Factory view in iTerm2 (Factory and Labs tabs).

## Boundary check

| Clause | Boundary line | Inside it | Changes what a reader expects |
| --- | --- | --- | --- |
| C1 | D26 states the view is one tab per Agent | no: the tab count and the attach command are the clause's own subject, and the User asked for the change | yes — a direction change, so the User decides |
| C2 | the calls table names the commands | no | yes — a contract change, so the User decides |
| C3 | the row states the tab mapping | no | yes |
| C4 | the example summary quotes the CLI | no | no — the string is already updated in code and tests |

## What the code already does

- `MacosItermApi.open_window` wraps the command `sh -lc '<command>'`.
- `shared/domain/rules/tmux_tabs.py`: `tab_of(role)`.
- `TmuxCliApi`: `new_window` opens a pane in a tab; `windows()` reads `list-panes`; `kill_window` runs
  `kill-pane`; `open_placeholder`; `view_attached`.
- `LaunchSessionHandler` passes `tab_of(command.role)`.
- `open_view` skips an attached view, creates the Labs placeholder, then opens the window.
- Gates: 5,828 tests pass, ruff clean.

## Open item the proposal cannot settle

iTerm2 3.7.3 still opened the two tmux windows as two **windows** on the VM after `OpenTmuxWindowsIn` was
set to `1`. The setting that controls it has not been found yet, so C3's "must be on" names the behaviour,
not a verified key. Story 1.22 must verify it on a real Mac and, if no key exists, state the manual step
in the runbook instead of promising it.
