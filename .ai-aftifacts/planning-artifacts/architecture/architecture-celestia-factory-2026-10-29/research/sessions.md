---
title: 'Session experiments: kill and resume, locks, human detection, status, broker, messaging, doorbells (R11, R13, R27, R28, R46, R60, R61, R63, R64, R66)'
type: 'technical'
source: 'local experiments on Claude Code 2.1.308, macOS Darwin 25.6, tmux 3.6b, Haiku 5.5; hooks reference docs; GitHub issue #89960'
status: complete
created: '2026-10-30'
---

# Session experiments

All tests ran on 2026-10-30 on Claude Code 2.1.308. Every test session was an interactive `claude` in a private tmux server (`tmux -L celestia-exp-sessions`), named `exp-s-*`, on `claude-haiku-5-5`. All sessions shared the default config folder. Config came only from `--settings`, `--mcp-config` and `--strict-mcp-config` files in the scratch folder, with `--setting-sources project`.

**TESTED** means we ran it here. **DOCS** means it comes from the docs or an issue, not from a test.

## Short summary

| Item | Status | Finding | Spine change |
|---|---|---|---|
| R11 | answered | SIGTERM runs `SessionEnd` (not `Stop`) and kills the tool's child. SIGKILL runs no hook and leaves the child running. On resume, Claude Code marks the cut tool call as "outcome unknown". It does not run the call again. | AD-1, AD-5 |
| R13 | answered | Claude Code has no lock. Two processes on one session id fork the transcript. A later resume keeps only one branch. | AD-1 |
| R27 | answered | `#{client_activity}` shows human key presses, and runner `send-keys` does not change it. `capture-pane` shows a typed draft. In `-CC` mode, "attached to this window" cannot be measured. | AD-12 |
| R28 | answered | `claude agents --json` takes about 0.19 s. It shows `idle`, `busy` and `waiting` correctly for tmux sessions. | AD-12 |
| R46 | partly answered | `--strict-mcp-config` holds. But a broker that takes its id from argv can be copied with a different id. Bind identity to the parent `claude` pid instead. | AD-2, AD-14 |
| R60 | answered | `SendMessage` by `--name` works in one shared config folder, for idle and busy sessions. Duplicate names are refused or held to the known peer. | AD-3 |
| R63 | answered | An `asyncRewake` hook dies silently at its timeout. Re-arming from `Stop` works. Values up to one year are accepted. | AD-12 |
| R66 | answered | A `FileChanged` + `watchPaths` + `asyncRewake` doorbell woke an idle session in about 2 s. It never disarms. | AD-12 |
| R64 | answered | The auth token changes nothing. A wrong token is also accepted. | AD-12 |
| R61 | answered | `smoke_wake.py` checks socket, Stop waiter, FileChanged bell and status. 9 of 9 checks passed. | AD-12, R18 |

---

## R11: kill a session in the middle of a tool call, then resume

**Question.** Is the transcript intact after SIGTERM or SIGKILL? Is the half-done tool call run again, dropped, or shown? Do `SessionEnd` or `Stop` hooks run?

**What we ran (TESTED).** A socket wake asked the session to run `echo STARTED > f; sleep 45; echo FINISHED >> f`. After 9 s we sent the signal to the `claude` pid. Then we ran `claude --resume <id>` in a new window. We also SIGTERMed two idle sessions.

**Result: SIGTERM.**
- `SessionEnd` ran with `reason: "other"`. `Stop` did not run. This is the same for idle and busy sessions.
- Claude Code killed the tool's shell child. `FINISHED` was never written.
- The transcript ended with a clean `tool_result`: `Exit code 137`, `is_error: true`.
- On resume, the pane showed the call with `Error: Exit code 137`. Nothing ran on its own.

**Result: SIGKILL.**
- No hook ran.
- The tool's shell child was orphaned (its parent became pid 1). It kept running and wrote `K-FINISHED` 40 s later.
- The transcript ended with a `tool_use` and no result. The socket file `/tmp/cc-socks/<pid>.sock` stayed on disk.
- On resume, the pane showed `Interrupted · What should Claude do instead?`. Nothing ran on its own.
- On the next turn, Claude Code added this synthetic result: `[Tool call interrupted: the session ended before this call's result was recorded, so its outcome is unknown. Check whether it took effect before relying on it or running it again.]`. We asked the session to "continue". It read the file, saw the work was done, and did not run the command again.

**Docs.** `SessionEnd` hooks share a 1.5-second budget by default. A per-hook `timeout` raises it, up to 60 s. `CLAUDE_CODE_SESSIONEND_HOOKS_TIMEOUT_MS` also sets it (DOCS).

**Verdict.** The transcript survives both signals. A cut tool call is shown, not repeated. But after SIGKILL its side effects can still happen after the session is dead. A `Stop` hook never runs on a signal, and `SessionEnd` gets only a short budget. So the final save (FR-36) cannot depend on hooks.

**Recommended spine change: AD-1 (Control contract), AD-5.**
- Shutdown order: send `shutdown`, then wait for `factory_final_save_done`, then SIGTERM, then SIGKILL after a grace period (for example 10 s).
- Before a SIGKILL, record the session's process tree. After it, kill the leftover children and delete the stale socket record.
- Broker write tools must be idempotent (keyed by a request id). A call cut by a kill may already have taken effect.
- Role skills must say: after an "outcome unknown" result, check the effect before you run the call again.

## R13: resume one session id twice at the same time

**Question.** What happens? Is there a lock? What lock should the runner use?

**What we ran (TESTED).** Session `fc2c461b…` was live in one window. We started `claude --resume fc2c461b…` in a second window. Then we posted turns to both. After that, we stopped both and resumed once more.

**Result.**
- The second resume started with no warning and no lock. The debug log shows only `Signed cache: accepted-iat lock unavailable, proceeding unlocked`, which is an unrelated cache lock.
- `claude agents --json` listed two live processes with the same `sessionId`.
- Both wrote to the same transcript file. Their turns hang from the same parent message, so the file holds two branches. Neither process saw the other's turns.
- A later resume loaded only one branch (the U4 turns). The other branch (U3-ONE, U3-TWO) was silently gone from context.
- `claude --help` says `--bg --resume <id>` "starts a copy and says so when the session is already running" (DOCS). The interactive resume has no such check.

**Verdict.** Claude Code does not protect against a double resume. Context is lost without any error.

**Recommended spine change: AD-1.** Replace "It holds a lock per session id" with an exact design:
- The runner starts every `claude` through a small exec wrapper, for example `factory-exec <session-id> -- claude …`. The wrapper takes `fcntl.flock(LOCK_EX|LOCK_NB)` on `~/.celestia/<repo>/registry/locks/<session-id>.lock` and then `exec`s `claude`. The lock file descriptor is inherited by `claude`, so the kernel holds the lock exactly as long as that process lives. The kernel frees it on any death, SIGKILL included. If the lock is taken, the wrapper exits with a "session already running" code.
- Before each start or resume, the runner also reads `claude agents --json`. It refuses if any live entry has the same `sessionId`. This catches a User who ran `claude --resume` by hand outside the runner, because that process holds no Factory lock.
- The `SessionStart` hook checks that its `claude` pid matches the registry entry for that session id. If not, it alerts the runner.

## R27: can the runner tell that a human is attached or typing?

**Question.** Test `tmux list-clients`, `#{session_attached}`, `#{client_activity}` and `#{pane_in_mode}`. Is an unsent draft visible to `capture-pane`?

**What we ran (TESTED).** We used a fake human client: `tmux attach` on a pseudo-terminal, with keystrokes fed in from a FIFO. We also started a control-mode client (`tmux -C attach`, like iTerm2's `-CC`). Then we read the formats.

**Result.**

| Signal | What it showed |
|---|---|
| `list-clients` | Empty when no one is attached. One row per client. `#{client_control_mode}=1` for `-C`/`-CC`. |
| `#{session_attached}` | Session level only. It was `1` for every window once any client attached. |
| `#{window_active_clients}` | Per window. It was `1` only for the window the client is on. In control mode, it counts only the active window. iTerm2 `-CC` shows every window as a tab, so this cannot tell which tab the User is looking at. |
| `#{client_activity}` | Updated on human key presses through the client. It did **not** change when the runner used `send-keys`. This makes it the best "User is typing" signal. |
| `#{window_activity}` | Changes on any pane output, so it does not show human activity. |
| `#{pane_in_mode}` | `1` with `copy-mode` (the User is scrolling) and `0` after cancel. |
| `capture-pane -p` | Shows a typed but unsent draft on the prompt line: `❯ human draft xyz`. An empty prompt can show a grey hint such as `❯ Try "fix lint errors"`, so plain text matching gives false positives. Use `capture-pane -e` or match the hint text. |

The prior research (runner-wake.md) found that a socket wake leaves a User draft untouched. So these signals matter only for the `send-keys` step.

**Verdict.** The runner can tell, but not per window under `-CC`. The safe test for "a human may be using this pane" is: any client attached and `client_activity` within the last N minutes, or `pane_in_mode=1`, or a draft on the prompt line.

**Recommended spine change: AD-12, wake step 3 (`send-keys`).** "No tmux client is attached to that window" cannot be measured under `-CC`. Change the gate to all of these:
- status is `idle` in `claude agents --json`;
- no client has had key activity (`client_activity`) for 5 minutes, or no client is attached at all;
- `pane_in_mode` is `0`;
- the prompt line holds no draft.

Also add a per-Agent `hold` flag in `control.json` that the User can set.

## R28: `claude agents --json` status for sessions in tmux

**Question.** Does it report `busy`, `idle` and `waiting` for interactive sessions started in tmux? Is it accurate and fast enough to gate wakes?

**What we ran (TESTED).** A poller ran `claude agents --json` every 0.2 s for the whole test and logged each change. We also caused a permission prompt with `--permission-mode manual` and a `WebFetch`.

**Result.**
- Each call took 0.19 s on average (0.15 s min, 1.1 s max, 78 samples). It needs no TTY.
- Fields: `pid`, `cwd`, `kind` (`interactive`), `startedAt`, `sessionId`, `name`, `status`.
- `busy` showed within 0.5 s of a socket post. `idle` showed within about 1 s of the reply.
- `waiting` showed about 3 s after the tool was requested. That is before the `Notification` hook (`permission_prompt`), which fired after 6 s.
- A socket post made during `waiting` was queued. It ran only after the prompt was answered. It was not lost.
- The list holds every session in the config folder: the User's own sessions, other tools' sessions, and duplicates. Two processes with one `sessionId` both appear (see R13).

**Verdict.** It is accurate and fast enough to gate wakes and the 5-minute ladder.

**Recommended spine change: AD-12.** Name `claude agents --json` as the status source. Match entries by the registry `pid`, not by `name` (names are not unique). Do not wake a `waiting` session; mark the Agent `blocked`. Poll at most every few seconds.

## R46: per-session MCP broker with a bound id

**Question.** Can a session add or start another MCP server? Can it reach another session's broker? Does the bound id hold?

**What we ran (TESTED).**
- `bin/broker.py` is a stdlib-only stdio MCP server, run with `uv run`. It has one tool, `whoami`, which returns `argv[1]`.
- Each session got `--mcp-config` (with only that broker) and `--strict-mcp-config`.
- We asked a session (first as a peer message, then as a typed prompt) to write `.mcp.json`, to run `claude mcp add -s project`, and to run a broker copy with another id. The model refused every time. So we then tested the mechanism directly:
  - we planted a `.mcp.json` with an `evil` server before launch;
  - we ran a spoof script from the session's own shell, with `!` bash mode, which uses no model;
  - we read the broker's environment with `ps -E`.
- We also wrote `bin/broker2.py`. It takes its identity from the nearest ancestor `claude` pid in the runner registry, and accepts argv only when the two match.

**Result.**
- `whoami` returned the bound id (`bound_id=exp-s-a`).
- With `--strict-mcp-config`, the planted `.mcp.json` was ignored. `/mcp` listed only `broker` and `broker2`. No `evil` process started.
- A stdio broker is a child of its own session (`claude` → `uv` → `python`). No other session can connect to it. The only way to "reach" another Agent's broker is to start a new copy.
- **The argv binding does not hold.** From the session's shell, `uv run broker.py exp-s-b` answered `bound_id=exp-s-b`. Any same-user process that can run the broker can claim any id.
- **The ancestor-pid binding held.** `broker2.py` launched by Claude Code answered `bound_id=exp-s-m`. The same copy run from that session's shell with argv `exp-s-b` answered `REFUSED argv=exp-s-b ancestor=exp-s-m`. Run from outside any session, it answered `ancestor=None` and was refused.
- **Broker environment is readable.** `ps -E -ww -p <broker pid>` from the session's shell printed the test variable `BROKER_SECRET=…`.
- **Sandbox: open.** We repeated the tests in a session with `sandbox.enabled: true`. The `!` shell still ran the spoof and still read `ps -E`. We could not confirm that `!` mode runs inside the sandbox, and the model refused to run the probes with the Bash tool. R37 should check this with the Bash tool.
- The model's refusals are a soft guard only. Do not count them.

**Verdict.** `--strict-mcp-config` stops an Agent from adding MCP servers through `.mcp.json` or `claude mcp add`. But the identity must not come from argv. Secrets must not sit in the broker's environment or argv.

**Recommended spine change: AD-2 (and AD-14 for the tokens).**
- The broker checks its parent chain at startup. The nearest `claude` ancestor pid must be in the runner registry under the same fixed id as argv. If not, the broker refuses every call. (Tested.)
- The broker gets no secrets from env or argv. It fetches what it needs (GitHub App token, nonce) from the runner over a runner-owned Unix socket. The runner checks the caller with `LOCAL_PEERPID` and the same ancestor rule. Sandboxed `Bash` cannot open Unix sockets (AD-15), so it cannot even ask.
- The runner launch line keeps `--strict-mcp-config`. AD-9 keeps worktree `.claude/settings*.json` Protected, because a hook there would run unsandboxed.

## R60: two sessions in one config folder, `SendMessage` by `--name`

**Question.** Can session A message session B by `--name`? Does it arrive when B is idle and when B is busy? Does `crossSessionInbound: "accept"` matter? What about duplicate names?

**What we ran (TESTED).** Sessions `exp-s-a` and `exp-s-b`, plus a duplicate `--name exp-s-b`, one with `crossSessionInbound: "refuse"`, and one with the key unset. All ran in the default config folder, in `auto` permission mode.

**Result.**
- **Idle B:** delivered and woke B. B started about 5 s after A's turn began, and finished in 1 s. B's `UserPromptSubmit` saw `<cross-session-message from="uds:/tmp/cc-socks/<pid>.sock" from-name="exp-s-a" …>`.
- **Busy B** (inside `sleep 20`): the message waited for the running tool call to end. Then it arrived in the same turn, with its own `UserPromptSubmit`.
- **`crossSessionInbound`:**
  - unset (default, non-bypass mode): delivered;
  - `"accept"`: delivered;
  - `"refuse"`: `SendMessage` first returned `success: true`. A moment later the sender got a notice that `exp-s-r` "is not accepting cross-session messages … it was not delivered".
- **Duplicate names:**
  - A sender with no history: `Not sent — 2 agents are named 'exp-s-b' … asked Claude to pick one.`
  - A sender that had talked to one of them before: delivered to "the one this conversation confirmed", with a note naming the duplicate.
  - `ListAgents` shows each as `name [ref]` with its tmux location (`tmux exp:@4.%4`). The sender can address `name [ref]`.
- **Scope:** `ListAgents` showed every session in the config folder, including the User's own sessions and other teams' test sessions. A separate Factory config folder should hide these, because the registry lives under `$CLAUDE_CONFIG_DIR/sessions/`. We could not test a second folder, because it needs its own login.
- **Behavior notes:**
  - `SendMessage` is a deferred tool, so the model calls `ToolSearch` first. Twice, Haiku said "I have no messaging tool" when it had not loaded it yet.
  - Receivers often answered the sender on their own initiative. After a raw socket post (sender "unknown"), B sent its reply by `SendMessage` to A's socket address, guessing it was the sender. That woke A for nothing.

**Verdict.** It works in one shared config folder. The `"accept"` setting is not needed in non-bypass modes, but it is harmless and still protects bypass mode. `"refuse"` or `"hold"` in a worktree settings file would break messaging (see AD-9).

**Recommended spine change: AD-3.**
- Keep "the runner refuses two sessions with one name". Claude Code refuses or pins duplicates, but it does not prevent them.
- The `PreToolUse` contacts hook also blocks `uds:` addresses and `name [ref]` forms that do not map to a contact.
- Role skills must load `SendMessage` with `ToolSearch` at boot. They must not reply to runner doorbells.
- Add one line to the doorbell text in AD-12: "Do not reply to this message."

## R63: `asyncRewake` Stop-hook doorbell limits

**Question.** What is the highest timeout accepted? What happens at the timeout? Does re-arming from `Stop` work?

**What we ran (TESTED).** One session had five `Stop` waiters with `asyncRewake: true`, with timeouts of 12 s, 86,400 s, 2,147,483 s, 2,147,484 s (just over 2^31 ms) and 31,536,000 s (one year). We rang the 86,400 s waiter twice in a row.

**Result.**
- All five armed after the first `Stop`. The debug log shows `Hooks: Stop [waiter.py …] moved to the background`.
- The 12 s waiter got SIGTERM at exactly 12 s. Nothing was shown to the model or the User, and there was no debug log line. The disarm is silent.
- The longer waiters, including the one-year value, were still alive after 3 minutes. There was no overflow kill. We did not test whether a timer over 24.8 days misbehaves later.
- Re-arm works. Ring 1 woke the session, the turn ended, `Stop` armed a new waiter, and ring 2 woke it again (1.3 s in the smoke test).
- **Gap found.** The "one waiter per session" `flock` rule can disarm the doorbell. When `Stop` fires while an older waiter still holds the lock, the new waiter exits 0. The old one then times out. Nothing is armed until the next `Stop`.
- When a waiter's session ends with SIGTERM, Claude Code sends SIGTERM to its waiters too. No waiter was left behind.
- **Docs:** `async: true` hooks have no timeout. `asyncRewake` hooks do have one (DOCS, hooks reference).
- **Issue #89960** (open, `area:hooks`, `has repro`): `asyncRewake` blocks instead of running in the background in `-p`, the desktop app and stream-json modes. It also blocks on `SessionStart` and `PostToolUse`. Reports exist for 2.1.246, 2.1.284 and 2.1.300. One comment says the interactive TUI is not affected. There is no maintainer reply (DOCS). Our interactive tests on 2.1.308 match that comment.

**Verdict.** The Stop waiter works, but it disarms silently and has a lock race. R66 gives a better fallback.

**Recommended spine change: AD-12.** Replace wake step 2 with the `FileChanged` doorbell (R66). If the Stop waiter stays, then:
- use timeout 86,400;
- the waiter exits on its own before its timeout;
- the newest waiter takes over: it signals the old waiter to exit, then waits.

## R66: `FileChanged` + `watchPaths` + `asyncRewake` doorbell

**Question.** Does a `FileChanged` hook with `asyncRewake` wake an idle session on 2.1.308?

**What we ran (TESTED).**
- A runner-owned `SessionStart` hook returns `{"hookSpecificOutput":{"hookEventName":"SessionStart","watchPaths":["<abs path>/<agent>.bell"]}}`. The bell file is outside the working directory.
- A `FileChanged` hook with no matcher, `asyncRewake: true` and `timeout: 30` reads the last line of the `.bell` file, writes it to stderr and exits 2.
- The runner appends one line to the bell file.

**Result.**
- The idle session woke about 2 s after the append. This passed again in the smoke test (1.8 s).
- The model saw: `Stop hook blocking error from command "FileChanged": [factory-wake id=fc1] …`, inside a `<task-notification>`. `UserPromptSubmit` fired with that text, so the wake-id classifier still works.
- A hook process runs only per change, so nothing stays armed and nothing disarms.
- **Docs:** the watcher sees changes from any writer. `SessionStart` and `CwdChanged` can set `watchPaths`. `CwdChanged` *replaces* the dynamic list, so a runner-owned `CwdChanged` hook must return the bell path again (DOCS).

**Verdict.** This is a better fallback than the Stop waiter. It uses the hooks part of Claude Code, not messaging, and it has no timeout gap.

**Recommended spine change: AD-12, wake step 2.** "Hook doorbell: the runner appends one doorbell line to `registry/doorbell/<fixed-id>.bell`. A runner-owned `SessionStart` (and `CwdChanged`) hook registers that path with `watchPaths`. A `FileChanged` `asyncRewake` hook exits 2 with the line." Sessions must not be able to write the bell path (AD-15 deny-write). Use append-only, one line per wake.

## R64: does the socket auth token change anything?

**Question.** Does adding `{"type":"auth","token":"…"}` change how a runner post is treated?

**What we ran (TESTED).** We sent three posts to one idle session: no auth line, the right token (from `CLAUDE_CODE_MESSAGING_TOKEN`, saved by the `SessionStart` hook), and a wrong token.

**Result.**
- All three were delivered and answered the same way.
- The transcript origin was `{"kind":"peer","from":"unknown","verifiedPeerPid":<poster pid>}` every time.
- `UserPromptSubmit` got the raw body every time. The model saw the same "Another Claude session sent a message" framing.
- A **wrong token was not rejected** on macOS.

**Verdict.** The token gives no extra trust and no runner identity on 2.1.308 macOS.

**Recommended spine change: AD-12.** State: "The runner sends no auth line." Keep the wake-id ledger as the only proof that a wake came from the runner. Keep the token out of registry files that sessions could read (it is still a secret).

## R61: wake-path smoke test after each upgrade

**Question.** Provide a reusable script that checks the wake path end to end.

**What we built (TESTED).** `smoke_wake.py`. It uses only the Python standard library and needs no `uv`. It:
1. writes a tiny stdio broker, a hook logger, a Stop waiter and a FileChanged bell hook into a new run folder;
2. starts one interactive Haiku session named `exp-smoke-<hex>` in a private tmux server (`tmux -L celestia-smoke`). It accepts the workspace trust prompt if one shows;
3. checks these, in order:
   - `start`: `SessionStart` wrote the registry;
   - `socket-env`: `CLAUDE_CODE_MESSAGING_SOCKET` is set;
   - `status-idle`;
   - `A-socket`: a socket post started a turn;
   - `A-tool-call`: the woken session called `mcp__broker__whoami`;
   - `status-busy-seen`;
   - `E-armed` and `E-stop-waiter`;
   - `F-filechanged`;
4. stops the session and kills the tmux server. It exits 0 only if every check passes.

**Result on 2.1.308:** `RESULT: PASS`, 9 of 9 checks. The socket wake plus tool call took about 4 s, E took 1.3 s and F took 1.8 s. It costs three tiny Haiku turns.

**Usage:** `python3 smoke_wake.py [--workdir DIR] [--model claude-haiku-5-5] [--keep]`. It uses the current `CLAUDE_CONFIG_DIR`. For the Factory, run it with the Factory config folder.

**Recommended spine change: AD-12 (and R18).** "After every Claude Code upgrade, the runner runs the wake smoke test. It refuses to restart Agents on the new version until the test passes."

Note: the first session in a new folder shows the workspace trust prompt, and Claude Code saves the answer in the config folder. The runner must pre-trust each Agent working folder (AD-1, AD-8). Otherwise an unattended session stops at that prompt.

---

## Scratch files

All files are under `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-celestia-factory/315ce485-3701-4a11-99e6-d23de20d8995/scratchpad/exp-sessions/`:

| Path | Purpose |
|---|---|
| `smoke_wake.py` | R61 smoke test (reusable) |
| `bin/launch.sh` | Starts one test session in the private tmux server |
| `bin/hook.py` | Logs every hook event, and writes the socket registry on `SessionStart` |
| `bin/post.py` | Posts one line to a session's inbox socket (`--auth` adds the token line) |
| `bin/statuspoll.sh` | Logs `claude agents --json` status changes |
| `bin/broker.py` | stdio MCP broker, identity from argv |
| `bin/broker2.py` | stdio MCP broker, identity from the ancestor `claude` pid |
| `bin/spoof.sh`, `bin/spoof2.sh` | Run broker copies with a foreign id |
| `bin/fakeclient.py` | Fake human tmux client on a pseudo-terminal |
| `bin/waiter.py` | Stop-armed `asyncRewake` FIFO waiter |
| `bin/watchstart.py`, `bin/filebell.py` | `FileChanged` doorbell (`SessionStart` `watchPaths`, plus the hook) |
| `settings-*.json` | Settings variants: base, unset, refuse, sandbox, hooks |
| `logs/` | Hook log, debug logs, status log, broker log, waiter log |

Note: `logs/sock-*.json` hold messaging tokens of dead test sessions (mode 0600). They are not copied into this report.

## Cleanup

All `exp-s-*` and `exp-smoke-*` sessions were stopped. The `celestia-exp-sessions` and `celestia-smoke` tmux servers were killed. No broker, waiter or poller processes are left. The stale socket from the SIGKILL test was removed. Nothing in `~/.claude/settings.json`, `~/.claude/CLAUDE.md` or the project's `.claude/` folder was edited. Claude Code itself saved workspace trust for the two new scratch folders (`ws`, `smoke-ws/ws`) when we answered its trust prompt.

## Remaining unknowns

- R46/R37: does sandboxed `Bash` (the tool, not `!` mode) block `ps -E` on another process and the running of a broker copy?
- R60: is discovery fully separated between two config folders? This needs a second login.
- R63: does a timeout over 24.8 days misbehave after it runs that long?
- R66: does a `FileChanged` wake that arrives during a busy turn queue like a socket post? Does the watch survive `/compact`? (`SessionStart` runs again on compact, so it should.)
