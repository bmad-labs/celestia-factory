# Sprint Change Proposal — iTerm2 view contract

- Date: 2026-10-31
- Status: Applied by the lead agent, 2026-10-31 (User authorized auto-apply when not against intent)
- Trigger: Story 1.9 planning (`.ai-aftifacts/implementation-artifacts/spec-1-9-watch-the-factory-in-iterm2.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

Story 1.9 needs contract detail that the design package does not hold:

1. **No interface for iTerm2.** `osascript` is an outside call, so it needs an interface in `shared/domain/apis/`. `shared-domain.md` lists none.
2. **No session check on `TmuxApi`.** The CLI must check `tmux -L celestia has-session -t factory` before it opens the view. `TmuxApi` has only `ensure_session()`, which also starts the session. The CLI must never start it.
3. **Two fixed timings are not in the timings table**: the 10 s session wait (in `macos-host.md` only) and the `osascript` timeout. The first `osascript` call waits until the User answers the macOS automation prompt.
4. **Failure row misses one case.** When the session does not come up within 10 s, the CLI prints the attach command and the reason, and exits 0, the same as the other failures.

## 2. Impact Analysis

- **Epic 1:** Story 1.9 only. No AC text changes.
- **Design:** `01-project-structure/shared-domain.md`, `01-project-structure/configuration.md`, `04-egress-api/macos-host.md`.
- **PRD and spine:** no change. D26 and AD-1 are built as written.
- **Intent:** no change. The proposal adds contract detail; it removes no requirement.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/01-project-structure/shared-domain.md` — API interfaces table

OLD:
```
| `TmuxApi` | `TmuxCliApi` | `ensure_session()`, `new_window(name, cwd, argv) -> TmuxWindow` (window id, pane pid), `kill_window(window)`, `send_keys(window, line)`, `pane_state(window) -> PaneState`, `windows()` |
```
NEW:
```
| `TmuxApi` | `TmuxCliApi` | `has_session() -> bool` (False also when tmux does not run), `ensure_session()`, `new_window(name, cwd, argv) -> TmuxWindow` (window id, pane pid), `kill_window(window)`, `send_keys(window, line)`, `pane_state(window) -> PaneState`, `windows()` |
```

OLD:
```
| `PowerApi` | `MacosPowerApi` | `hold_awake(pid)`, `on_battery() -> bool` |
```
NEW:
```
| `PowerApi` | `MacosPowerApi` | `hold_awake(pid)`, `on_battery() -> bool` |
| `ItermApi` | `MacosItermApi` | `open_window(command) -> str \| None` (None: the window opened; else the reason in plain words) — `celestia start` and `celestia open` only (D26) |
```

### 4.2 `designs/04-egress-api/macos-host.md` — ports line

OLD:
```
Ports: `KeychainApi`, `PowerApi`, `ProcessTreeApi`, and the launchd and login-env helpers, all in
```
NEW:
```
Ports: `KeychainApi`, `PowerApi`, `ProcessTreeApi`, `ItermApi`, and the launchd and login-env helpers, all in
```

### 4.3 `designs/04-egress-api/macos-host.md` — "iTerm2 view (D26)" table

OLD:
```
| Before | `tmux -L celestia has-session -t factory` must succeed (the runner made it); else the CLI waits up to 10 s, then prints the attach command |
```
NEW:
```
| Before | `tmux -L celestia has-session -t factory` must succeed (the runner made it); else the CLI checks again every 0.25 s for up to 10 s, then prints the attach command. The CLI never starts tmux. No `/Applications/iTerm.app`: no `osascript` call (an unknown app can show a macOS "Where is" dialog) |
| Switch | `celestia start` reads `open_iterm_on_start` from `<runtime>/config/factory.toml` itself, after `control.start` answered `ok`; a missing key or an unreadable file means `true` |
| Timeout | `osascript` 60 s `[ASSUMPTION]`; the first call waits for the User's answer to the automation prompt |
```

OLD:
```
| Failure | iTerm2 missing, or automation refused (`osascript` exit ≠ 0): print `tmux -L celestia -CC attach -d -t factory` and the reason; the Factory keeps running |
```
NEW:
```
| Failure | iTerm2 missing, automation refused (`osascript` exit ≠ 0, reason = last stderr line), `osascript` timeout, or no `factory` session after the wait: the summary ends with "Open the Factory view with: tmux -L celestia -CC attach -d -t factory (<reason>)."; exit 0; the Factory keeps running |
```

### 4.4 `designs/01-project-structure/configuration.md` — timings table

OLD:
```
| tmux command timeout | 10 s | `[ASSUMPTION]`: tmux answers in milliseconds; this only guards against a hung server |
```
NEW:
```
| tmux command timeout | 10 s | `[ASSUMPTION]`: tmux answers in milliseconds; this only guards against a hung server |
| iTerm2 view session wait | 10 s | `04-egress-api/macos-host.md`: `celestia open` can come before the runner made the session |
| `osascript` timeout | 60 s | `[ASSUMPTION]`: the first call waits for the User to answer the macOS automation prompt |
```
