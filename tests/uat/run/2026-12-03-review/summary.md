# Epic 8 sprint-review demo — run 2026-12-03

Demo runner: subagent (model `deepseek-v4.1-flash`, effort `low`). Guest `factory-lab`, booted with
`tart-box gui`. Evidence in `evidence/`. Product repo `~/uat/celestia-factory-test`, Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, shim `~/.celestia/bmad-labs-celestia-factory-test/bin/celestia`.

Setup note: a runner from an earlier session was alive at 07:27 with no court. Beat 1 needs "no runner",
so `celestia stop` ran first (exit 0, pids 667 and 2754 gone). Court state, `work/`, `logs/`, `spool/`
and the registry session files were reset as TC-8.1-01's Given says; `registry/runtime.json` stayed.

| Beat | Command | Observed stdout | Exit | Verdict |
| --- | --- | --- | --- | --- |
| 1. Sign-in before first start (8.5) | `celestia auth --json` / `celestia auth`, GUI Terminal, no runner | `{"status": "ok", "code": "CF000", "message": "Claude Code is logged in.", "data": {"state": "verified"}}` / `Claude Code is logged in.` | 0 / 0 | SHOWED |
| 2. Court seeds contacts (8.1) | `celestia start .ai-aftifacts/planning-artifacts`, then wait for `gate/state/.factory/contacts.json`, then `celestia status` | `Started on …/planning-artifacts. Agents running: Nahida, Zhongli, Domain Keeper, Neuvillette, Asmoday. …` / `Running. 5 working. Budget used today: 0 %. No health problem. No question for you.` | 0 / 0 | SHOWED |
| 3. Bad plan path refused (8.3) | `celestia pr open < beat3-request.json` from the product repo over SSH, then the same call from the PO's pane (TC-8.3-03 route) | SSH: `{"status": "refused", "code": "CF207", "message": "This process is not inside a session the Factory runner started"}` / PO pane: `{"status": "invalid", "code": "CF101", "message": "\`src/demo-bad-path.md\` is not a Plan path, and work unit spec-demo-bad-path names it; …"}` | 3 / 2 | SHOWED (PO pane only) |
| 4. One window, two tabs (8.6) | `celestia open` after `OpenTmuxWindowsIn=2`, `AutoHideTmuxClientSession=true` | `Opened the Factory view in iTerm2 (Factory and Labs tabs).` | 0 | SHOWED |
| 5. Stop says what it did (8.4) | `celestia stop` (court running), then `celestia stop` again with no Agent | First: `Stopping. Each Agent saves its work first. No health problem.` then `5 Agents are still saving. Waited 2 s.` … `4 Agents are still saving. Waited 89 s.` (no final sentence) / Second: `Stopped. No Agent runs.` | — / 0 | SHOWED (second call) |

## Beat detail

**Beat 1.** `beat1-auth.json`, `beat1-auth.txt`, `beat1-exit.txt`=0, `beat1-plain-exit.txt`=0,
`beat1-claude-status.json` holds `"loggedIn": true`. `beat1-auth-err.txt` empty. No `CF601`.

**Beat 2.** `beat2-contacts.json`: `may_message` holds 5 Roles, each naming the other 4. Contacts mtime
`2026-12-03T07:29:40.648`; first `session.started` (po) `2026-12-03T07:29:44.460Z`, so the file exists
before the first turn. `registry/sessions.json` has no `session.started` row; its earliest `started_at` is
`2026-12-03T07:29:44Z`, file mtime 07:30. `beat2-mtimes.txt` holds the per-Agent timestamps.

**Beat 3.** Fixture branch `plan/demo-bad-path` from `origin/staging`, plan unit
`path: src/demo-bad-path.md`, pushed. The briefed SSH call refused `CF207` (exit 3): the runner binds a
caller by its tmux pane, and an SSH shell has none. The TC-8.3-03 route (same request from the PO's pane)
answered `CF101` naming the path, exit 2. `beat3-prs-final.json` lists no `plan/demo-bad-path` PR. Two
earlier PO-pane attempts are kept: `CF206` (branch must be in the PO's worktree) and `CF610` (unit id
must match `spec-…`). Branch deleted locally and on `origin`; the PO worktree is back at `a761eca`.

**Beat 4.** `beat4-windows.txt`=1, `beat4-tabs.txt`=2, `beat4-title1.txt`=`↣ Factory`,
`beat4-title2.txt`=`↣ Labs`, `beat4-clients.txt`=1 (control mode). `beat4-windows-before.txt`=0,
prefs `2` and `1`. Screenshot **`beat4-iterm-window.png`** (window id 232): one iTerm2 window, tab bar
holding `↣ Factory` and `↣ Labs`, matching the AppleScript counts and titles. `beat4-iterm.png` and
`beat4-iterm3.png` are earlier full-screen captures; the first missed the window because iTerm2 placed it
at `400, 831, 1004, 1344`, below the visible area, so the window was moved to `80, 80, 1080, 700` and
captured by window id. `beat4-structure.txt` shows tab 1 carries 4 sessions (the court's Agent panes), tab
2 one session.

**Beat 5.** The first stop ran 195 s. `registry/stop.json` records `finished_at`
`2026-12-03T07:39:33Z`, four Agents `term_at` `07:39:22Z`, review-lead `final_save_at` `07:36:38Z`. The
CLI's own output stops at `Waited 89 s.` and no exit file was written: the CLI process was gone while the
runner finished the stop server-side. Cause not established. The second call, with no Agent running,
printed `Stopped. No Agent runs.` and exited 0.

## Findings (not fixed)

1. `celestia start` appends an AppleScript error to its own sentence:
   `(29:42: syntax error: A class name can't go after this identifier. (-2740))`. It comes from the view
   `start` opens on a cold iTerm2. The User-visible line mixes a success summary with an internal error.
2. The first `celestia stop` lost its final sentence: the CLI stopped writing at 89 s and left no exit
   code, while `stop.json` shows the stop finished at 195 s. The four Agents were terminated at the save
   limit rather than saving. Budget was already at 106 % ("Guard on: steps stopped") before the stop.
3. After `stop`, `celestia status` exits 1 with `The Factory runner is not running; run the command again
   in a minute`, so the post-stop state is an error, not a sentence.

## Restore

`OpenTmuxWindowsIn` = 1, `AutoHideTmuxClientSession` deleted (guest's measured state). iTerm2 quit, tmux
`-L celestia` server killed, `/tmp/beat*.sh` removed. No probe branch remains. VM left running.
