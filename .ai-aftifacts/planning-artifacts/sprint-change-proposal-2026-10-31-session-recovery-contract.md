# Sprint Change Proposal — session recovery contract

- Date: 2026-10-31
- Status: Proposed by the Story 1.11 build, 2026-10-31; accepted 2026-11-01 (batch, autonomous run)
- Trigger: Story 1.11 build (`.ai-aftifacts/implementation-artifacts/spec-1-11-keep-sessions-alive-through-crashes-and-closed-tabs.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

Story 1.11 needs contract detail that the design package does not hold, or holds in a form that cannot
work as written:

1. **The retry budget cannot be keyed by session id.** The intent says "one retry per session per runner
   process", keyed by session id. A resume without a transcript starts a fresh session with a new id
   (`claude-cli.md:43-45`). A `claude` that dies before it writes a transcript would then get a new retry
   budget at every tick, so the runner would start a new session every 5 s and never open the health
   problem. The budget is keyed by fixed Agent id instead: one retry per Agent per runner process.
2. **Two fixed numbers are not in the timings table.** 10 s for the launch crash window and 2 for the
   consecutive `claude agents --json` failures.
3. **The health key is open.** `claude-cli.md` says "a health problem" without a key. The build uses
   `claude-agents`.
4. **One key, two causes.** The same key holds the Agent-list failure and the session the runner stopped
   resuming. The "next good call closes it" rule must not remove the crash problem 5 s later, so the key is
   held open while a session stays stopped, and closed only when no cause is left.
5. **`windows()` has no return shape or format.** `tmux.md` lists the name in its format string, and
   `shared-domain.md` gives no return type.
6. **`session.ended` is not idempotent as written.** The record's example request id is
   `runner:session:<id>:end`, which a second tick would repeat with different `end_reason` and refuse with
   `CF104`. The marker of the registry entry makes the id unique per launch and stable across ticks.
7. **`modules.md` gives `sessions` a controller the story does not build.** The JSON-RPC entries of
   `SessionsController` arrive with Stories 1.12 and 1.14; the module registers its one tick entry on the
   use case until then.

## 2. Impact Analysis

- **Epic 1:** Story 1.11. No AC text changes.
- **Design:** `04-egress-api/claude-cli.md` (the retry state, the health key), `04-egress-api/tmux.md`
  (the `list-windows` row), `01-project-structure/shared-domain.md` (`windows()` and `TmuxWindowState`),
  `01-project-structure/configuration.md` (two timing rows, the health key),
  `01-project-structure/modules.md` (the tick entry, until the controller arrives), `02-factory-records/`
  (the `session.ended` example request id).
- **PRD and spine:** no change. AD-1 and AD-12 are built as written.
- **Intent:** no change. Every item adds detail the design leaves open, or makes one sentence buildable;
  none removes a requirement.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/01-project-structure/configuration.md` — two timing rows

Add after the `claude agents --json` timeout row:

```
| Launch crash window | 10 s (`LAUNCH_CRASH_WINDOW`) | AD-1 `[ASSUMPTION]`: a `claude` that ends this soon after its launch failed to start; one retry, then a health problem |
| `claude agents` failures before a health problem | 2 in a row (`AGENTS_FAILURES_BEFORE_PROBLEM`) | AD-1: one missed call changes nothing; two in a row is a lasting problem |
```

### 4.2 `designs/01-project-structure/configuration.md` — the health key

Add below the timings table:

```
`claude-agents` is the health problem key of this Story: two `claude agents --json` failures in a row, or a
session the runner stopped resuming inside its crash window. It holds both causes at once: it stays open
while a session is stopped, and closes on the first tick with neither cause.
```

### 4.3 `designs/04-egress-api/claude-cli.md` — status, crash retry and the retry key

OLD:

```
| Process exits within 10 s of launch | Reads the window's last lines; `crash`; retries once, then a `health.digest` problem and the DM is told |
| `claude agents --json` fails or times out (2 s) | Keeps the last known status for one tick; two failures in a row → `health.digest` problem |
```

NEW:

```
| Process exits within 10 s of launch | `crash`; retries once, then opens health problem `claude-agents` and does not resume it again |
| A session ends after 10 s | `window-closed` or `crash`, resumed with no health problem, and the Agent's retry budget starts again |
| `claude agents --json` fails or times out (2 s) | Keeps the last known status for one tick; two failures in a row → health problem `claude-agents`; the next good call closes it |
```

Add below the table:

```
The crash retry budget is one retry per fixed Agent id per runner process, and dies with the runner: a
restart adopts or resumes cleanly, which is a fresh budget. It is keyed by the Agent, not the session id,
because a resume without a transcript starts a fresh session with a new id and would otherwise get a new
budget at every tick. The spent retry is final for that runner: a later end is recorded and not resumed,
whatever `started_at` says; only a live session past the window clears the budget.
```

Two behaviours of the old crash row move to a later Story: reading the window's last lines (this Story
makes no `capture-pane` call) and telling the Delivery Manager (this Story makes no messaging call). The
tick records `crash` and opens the health problem only.

### 4.4 `designs/04-egress-api/tmux.md` — the `list-windows` row

OLD:

```
| List windows | `tmux -L celestia list-windows -t factory -F '#{window_id} #{window_name} #{pane_pid} #{pane_dead}'` | `RefreshSessionStatusUseCase` | closed or dead windows (`window-closed`) |
```

NEW:

```
| List windows | `tmux -L celestia list-windows -t factory -F '#{window_id} #{pane_pid} #{pane_dead}'`; tmux's own "no server running" or "can't find session"/"no such session" answers mean `[]` | `RefreshSessionStatusUseCase` | a missing window (`window-closed`) or `pane_dead: 1` (`crash`); any other failure raises `CF999` |
```

`#{window_name}` is dropped because the parser splits one line on whitespace and needs exactly three
fields: a window name with a space would break it.

### 4.5 `designs/01-project-structure/shared-domain.md` — `windows()` and its value object

OLD:

```
`kill_window(window)`, `send_keys(window, line)`, `pane_state(window) -> PaneState`, `windows()`
```

NEW:

```
`kill_window(window)`, `send_keys(window, line)`, `pane_state(window) -> PaneState`, `windows() -> list[TmuxWindowState]` (window id, pane pid, pane dead; `[]` when the session does not run)
```

Add to the value-object table:

```
| `TmuxWindowState` | One `list-windows` line: `window_id`, `pane_pid`, `pane_dead` |
| `SessionVerdict` | What one tick decided for one registry entry: `kind` (`live`, `window-closed`, `crash`, `keep`), `status`, `end_reason` |
```

### 4.6 `designs/02-factory-records/_catalog.json` — the example request id

Edit the `session.ended` entry of `_catalog.json`, then run `python3 tools/render_records.py` from
`designs/`: `02-factory-records/session.ended.md` is generated from the catalog and is never edited by hand.

OLD:

```
  "request_id": "runner:session:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5:end",
```

NEW:

```
  "request_id": "runner:session:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5:end:n-3f9a1c2b4d5e6f70",
```

Add below the fields table:

```
The runner writes `session.ended` with `final_save: false` for `window-closed` and `crash`: neither runs a
final save. The `request_id` ends with the launch marker of the registry entry, so a tick that sees the same
ended session again returns the first record instead of writing a second one (`CF104`).
```

### 4.7 `designs/01-project-structure/modules.md` — the sessions tick entry

Add below the `sessions` use-case table:

```
Until `SessionsController` gets its first JSON-RPC entry (Story 1.12, `hook.session-start`), the module
registers its one timer entry on the use case: `timer_entries(tick)` gives
`{"sessions.refresh-status": lambda: use_case.execute(RefreshSessionsRequest())}`, because a timer entry
takes no argument. The use case sends `LaunchSessionCommand` through the `CommandBus`. Story 1.12 moves it
onto the controller with the RPC entries, as guide §7.6 asks.
```

## 5. Implementation Handoff

- **Scope:** Minor. The User accepts or rejects each section; the lead applies the accepted edits.
- **Success:** the design checks run clean; the Story 1.11 tests stay green.
