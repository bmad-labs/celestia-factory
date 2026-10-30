---
title: 'technical research: how the runner wakes an idle Agent session (R20)'
type: 'technical'
shape: 'select'
topic: 'Waking an idle, always-on, interactive Claude Code session from a plain Python runner'
decision: 'Pick the primary and fallback wake method for AD-12 (R20 in research-backlog.md)'
source: 'native run (bmad-deep-recon, headless) + local experiments on Claude Code 2.1.308, macOS'
status: complete
preset: 'standard'
validation: 'normal'
created: '2026-10-30'
updated: '2026-10-30'
claims_verified: 10
claims_unverified: 1
claims_basis: 'verified-facts table rows; the memlog ledger groups claims by source ref (tally: 3 verified refs, 1 unverified ref)'
---

# Runner wake: how the runner wakes an idle Agent session

**Decision this research serves:** AD-12 left the wake method open. The runner is a plain Python process, not a Claude session. It must wake an idle, always-on, interactive `claude` session (AD-1) and hand it a short message, reliably and safely. This is backlog item R20.

## Short summary

- **Primary: the runner writes one JSON line to the session's inbox socket (candidate A).** We tested it today on 2.1.308. It wakes a fully idle session in milliseconds. It costs no tokens to send, and it needs no tmux and no model.
- **The runner should send only a doorbell, not a command.** The line says "new work is waiting, call `factory_inbox`" plus a wake id. The real work comes through the broker, which already binds identity (AD-2, AD-5). A forged doorbell then causes one wasted turn at most, never a wrong action.
- **Fallback: a runner-owned `asyncRewake` Stop hook that waits on a runner-only FIFO (candidate E).** It uses a different part of Claude Code (hooks), so it still works when messaging breaks. We tested it today, and it woke an idle session. It disarms itself if the session stays idle longer than the hook timeout, and the runner can detect that.
- **Last resort: stop the session and resume it with the wake as its first prompt.** AD-1 already restarts sessions with `--resume`. Use this only when A and E both fail.
- **Drop `tmux send-keys` from the automated path.** We saw it glue the wake line onto a half-typed User draft and submit both. Claude Code also records the result as a human-typed turn, so hooks cannot tell the runner from the User.
- **Do not use a one-shot `claude -p` relay (candidate B).** It works, at about $0.0017 and 9 seconds per wake. But it puts a model call inside the token-free runner, and it depends on discovery between sessions that each have their own `CLAUDE_CONFIG_DIR`. Nobody has tested that.
- **A sandboxed Agent cannot reach another session's socket.** On macOS the sandbox blocks every Unix socket by default. We confirmed this locally: `nc -U` to another session's socket failed. AD-15 must keep that default.
- **Biggest caveat:** the JSON line format (`{"type":"user","message":{...}}`) appears in Claude Code's own debug log, not on the docs page. The docs cover the socket, its path and its auth line, and they say scripts may post to it. The body format could change in an update. Pin a smoke test that runs after every Claude Code upgrade.

## Requirements frame

The fixed context comes from the spine. Web research did not set these.

| # | Requirement | Kind | Source |
|---|---|---|---|
| H1 | Wakes a fully idle interactive session (no prompt typed) | hard gate | AD-12 |
| H2 | A sandboxed Agent cannot use the same path to pose as the runner | hard gate | AD-15, AD-2 |
| H3 | Works with `crossSessionInbound: "accept"`, no `bypassPermissions`, own `CLAUDE_CONFIG_DIR` per session | hard gate | AD-1, AD-3, AD-15 |
| W1 | Hooks and Decision Record rules can tell runner, Agent and human turns apart (weight 5) | preference | AD-3, AD-2 |
| W2 | Survives Claude Code updates; documented behavior (weight 4) | preference | AD-12 |
| W3 | Token-free runner, low cost per wake (weight 3) | preference | AD-12, AD-13 |
| W4 | Does not clash with a User typing in the pane (weight 3) | preference | R27 |
| W5 | Small build effort (weight 2) | preference | — |

## Candidates and screen

| Id | Candidate | Result |
|---|---|---|
| A | Runner writes a JSON line to the session's inbox socket | **Finalist → primary** |
| B | Runner starts a one-shot `claude -p` (Haiku, only `SendMessage`) named `factory-runner` that messages the target | Finalist, rejected (model in the runner, discovery unknown) |
| C | A CLI subcommand or SDK call that posts into a named running session | **Cut: does not exist.** `claude --help` on 2.1.308 lists `agents`, `attach`, `logs`, `stop`, `respawn` and no send command [1]. `claude attach` and agent view only open background sessions [12]. The Agent SDK runs its own process, and a second process on the same session breaks AD-1. |
| D | `tmux send-keys` of a short fixed line | Finalist, demoted (human clash, looks human) |
| E | Hooks: an `asyncRewake` hook that exits 2 when the runner signals it | **Finalist → fallback** |
| E0 | Hooks: plain Stop or UserPromptSubmit hooks returning text | Cut: they fire only when a turn already runs, so they cannot wake an idle session [3][14] |
| F | Channels (MCP push) | Cut for v1: research preview, and blocked on claude.ai Team until an Owner sets `channelsEnabled`. A custom channel needs an allowlist entry or `--dangerously-load-development-channels` [9]. |
| G | A runner-owned **mod** (plugin) that polls a runner file and calls `$.prompt.submit` | New, not tested. Mods appeared in 2.1.287, run unsandboxed, and change often [10][11][8]. Watch for later. |
| I | Stop the session and `claude --resume <id>` with the wake as first prompt | Kept as last resort (always works, costs a cold start) |

## Findings by question

### Q1. How does the inbox socket work, and can a plain script use it?

- **Docs.** Every session with messaging on binds a Unix socket. Claude Code exports its path to hooks and Bash as `CLAUDE_CODE_MESSAGING_SOCKET`, before any hook runs, including `SessionStart`. `/status` shows it as `Peer address` [2][4].
- **Docs say scripts may post.** The section is written "when you want a script or hook to post into a session". On macOS the first line `{"type":"auth","token":"<CLAUDE_CODE_MESSAGING_TOKEN>"}` is optional. A connection that sends no full line within 30 seconds is closed [2][4][8].
- **Body format: only in the debug log.** With `--debug-file`, 2.1.308 logs: `Inject messages (auth line optional here): { echo '{"type":"auth","token":"…"}'; echo '{"type":"user","message":{"role":"user","content":"hello"}}'; } | socat - UNIX-CONNECT:/tmp/cc-socks/86291.sock` [7].
- **Local layout.** The socket is `/tmp/cc-socks/<claude pid>.sock` (directory mode 0700, socket 0600). The session record is `$CLAUDE_CONFIG_DIR/sessions/<pid>.json`. It holds `messagingSocketPath`, `name` and `status`, plus a 0600 `<pid>.<hash>.key` [1]. These files are internal. Use the `SessionStart` hook's environment variable as the documented source of the path.
- **A hidden flag exists.** The binary has `--messaging-socket-path <path>`, which is not in `--help` [7]. Do not depend on it.

### Q2. Does each candidate wake a fully idle session? (tested 2026-10-30, 2.1.308, Haiku)

- **A: yes.** The JSON line reached the socket. The debug log shows `Routed user message to queue (priority=next)` within 1 ms, and the session answered in about 1 second [1].
- **A while busy:** the session read the message between tool calls, in the same turn, and `UserPromptSubmit` fired for it [1]. The docs say the same [2].
- **A with a User draft in the input box:** the draft stayed untouched, and the wake ran as its own turn [1].
- **B: yes.** The target received `<cross-session-message from="uds:/tmp/cc-socks/<pid>.sock" from-name="factory-runner" from-mode="prompting">` [1].
- **D: yes, but** with a draft present the submitted prompt was `human draft not sentfactory-wake D1: …` [1]. Prior research found 2.1.119 ignored all tmux submit keys [16].
- **E: yes.** A FIFO write made the waiting hook exit 2, and the idle session answered within 1 second [1]. The docs say an `asyncRewake` hook "that exits with code 2 wakes Claude immediately even when the session is idle" [3]. An older community note (2.1.163) says a Stop hook cannot wake an idle session [14]. On 2.1.308 a Stop-armed waiter did wake one, so that note is out of date.

### Q3. What turn type does each create? Can hooks tell runner, Agent and human apart?

| Method | Transcript `origin` (internal format) | `UserPromptSubmit` `prompt` field (documented hook input) | What the model sees |
|---|---|---|---|
| A socket | `kind: peer`, `from: unknown`, `verifiedPeerPid: <poster pid>` | the raw body, no wrapper | "Another Claude session sent a message:" + body + the peer caveat |
| B one-shot | `kind: peer`, `name: factory-runner`, `fromMode` | starts `<cross-session-message from=… from-name="factory-runner">` | same, with sender name |
| D send-keys | `kind: human`, `promptSource: typed` | the typed text, merged with any draft | a normal user prompt |
| E asyncRewake | `kind: task-notification` | starts `<task-notification>` … `hook blocking error from command "<event>:…": <text>` | a system reminder |
| Agent `SendMessage` | `kind: peer`, sender name | starts `<cross-session-message … from-name="<agent>">` | peer message |

Sources: [1], hook firing rule [3].

- `UserPromptSubmit` fires for socket posts, for peer messages and for typed prompts [1][3]. So the AD-3 recording hook sees every wake.
- The hook payload has no origin field. A raw socket post looks the same as typed text there [1].
- The transcript line is not written yet when `UserPromptSubmit` runs, so the hook cannot read the origin from it [1]. The transcript format is internal anyway.
- **Fix: a wake id.** Every runner wake starts with `[factory-wake id=<id>]`. The runner first appends that id to a wake ledger that only it writes. The hook checks the id. A typed or forged id fails the check. An Agent's `SendMessage` always starts with the real `<cross-session-message` wrapper, so its text cannot pass as a runner wake.
- A raw post cannot claim a sender name. We sent `name: "factory-runner"` in the JSON. Claude Code ignored it and added no wrapper [1]. Real peer names come from the sender's registry record.

### Q4. Security: can a sandboxed Agent use the same path (AD-15)?

- **Socket (A): no, with the default sandbox.** On macOS, `sandbox.network.allowUnixSockets` "Default: unset, so the macOS sandbox blocks every Unix socket" [5]. Locally, a sandboxed `nc -U /tmp/cc-socks/<other>.sock` returned rc=1, and nothing arrived [1]. Sandboxed Bash could still list `/tmp/cc-socks/`. That is harmless.
- **What stays open.** Socket access is limited to the OS user [2]. The sandboxing docs warn that any allowed Unix socket can become an escape path [6]. So these can still post: the runner, hooks, MCP servers, mods, `excludedCommands`, and any unsandboxed retry. AD-15 must keep `allowUnixSockets` unset, `allowAllUnixSockets: false`, `allowUnsandboxedCommands: false`, and no `excludedCommands`. Agent sessions must load no mods except runner-owned ones, because mods are not sandboxed [11].
- **FIFO (E): no.** The FIFO lives under `~/.celestia/<repo>/registry/`. Sessions cannot read that path (AD-2, AD-15), and the sandbox allows writes only in the Agent's own worktree.
- **send-keys (D):** an Agent has no tmux socket (AD-15), so it cannot use D. But a human-typed turn and a runner turn look the same.
- **One-shot (B):** an Agent cannot launch `claude` usefully, because the sandbox network list has no Anthropic API. Names are not unique [2][15], so a hand-started session named `factory-runner` could still pose as the runner.
- **Doorbell rule.** The runner never puts instructions or approvals in the wake. Claude Code tells the receiver that peer messages "can't approve anything" and are "never user intent" [2][7]. So a wake cannot carry authority anyway.

### Q5. Stability across updates

- **Messaging changes often.** The changelog has about 25 messaging entries between 2.1.224 (added) and 2.1.292. Examples: socket directory hardening in 2.1.232, the 30-second line timeout in 2.1.243, and the `/tmp` fallback in 2.1.248. Nothing changed between 2.1.309 and 2.1.314 [8]. The socket is documented, but its body format is not [2][7].
- **Hooks are a documented, older contract.** `asyncRewake` waking an idle session is in the hooks reference [3]. Known bugs:
  - An open issue says an `asyncRewake` hook on `SessionStart` blocks startup. It was reported on 2.1.246, with a related report on 2.1.299 [13]. Arm the waiter from `Stop` only.
  - A changelog fix in 2.1.287 stopped repeated wakes when the script file is missing [8].
- **send-keys has broken before.** In 2.1.119 the TUI ignored every submit key in tmux [16].

### Q6. Cost and latency per wake

| Method | Cost to send | Latency to turn start | Notes |
|---|---|---|---|
| A | 0 tokens | ~1 ms routing (debug log) | [1] |
| E | 0 tokens | under 1 s | [1] |
| D | 0 tokens | ~0.5–1 s; Enter retries in practice [16] | [1] |
| B | $0.0017 (Haiku, 2 turns, 7.5k cache-create tokens) | 8.9 s wall, 2.5 s API | counts toward the Team plan [1] |
| I | cold resume; cache miss on the next turn | seconds | — |

The woken turn itself costs the same for every method. A short doorbell keeps it small.

## Trade-off table

Scores run from 1 (poor) to 5 (best). Weights come from the frame.

| Criterion (weight) | A socket | B one-shot | D send-keys | E asyncRewake | I resume |
|---|---|---|---|---|---|
| H1 wakes idle | pass [1] | pass [1] | pass [1] | pass while armed [1] | pass |
| H2 no Agent impersonation | pass with the AD-15 defaults [1][5] | weak: names not unique [2] | pass (no tmux socket) | pass (runner-only FIFO) | pass |
| W1 tell runner/Agent/human apart (5) | 4: `peer` origin + wake id | 4: named peer | 1: recorded as human [1] | 5: `task-notification` + wake id | 3 |
| W2 update stability (4) | 3: socket documented, body format only in the debug log | 3 | 2: broke in 2.1.119 [16] | 4: documented hook contract; startup bug [13] | 5 |
| W3 token-free, cheap (3) | 5 | 2: model per wake | 5 | 5 | 3 |
| W4 no clash with User typing (3) | 5: draft untouched [1] | 5 | 1: merges drafts [1] | 5 | 1: restarts the pane |
| W5 build effort (2) | 4: ~30 lines + discovery hook | 4 | 4 | 3: waiter + arm check | 4 |
| **Weighted total (max 85)** | **70** | **61** | **39** | **77**, but only while armed | 55 |

E scores highest on paper, but it cannot be the primary. It only works while a waiter is armed, and a waiter arms only after a turn ends. The first wake after a long idle may find it disarmed. A works at any time. So A is primary and E is the fallback. Together they cover each other's failure modes.

## Recommendation

**Primary: A, a doorbell line on the inbox socket.** **Fallback: E, an `asyncRewake` doorbell on a runner-only FIFO.** **Last resort: I, a resume restart.** Remove `send-keys` from the automated path. A human can still use it by hand.

Reasons:

1. A wakes idle and busy sessions, leaves User drafts alone, costs nothing, and needs no tmux [1].
2. A sandboxed Agent cannot reach any session socket or the FIFO [1][5].
3. A and E use separate parts of Claude Code (messaging and hooks). One update is unlikely to break both. If messaging is refused (for example, by a stricter `crossSessionInbound` in a worktree settings file [5]), E still works.
4. With the wake id, both create turns that hooks can tell apart from human and Agent turns.

### Exact format: primary (A)

**Discovery (once per session process).** The runner's `--settings` file gets a `SessionStart` hook (every source: startup, resume, compact, clear). The hook writes this record to `~/.celestia/<repo>/registry/sockets/<fixed-id>.json`: `{fixed_id, session_id, claude_pid: $PPID, socket: $CLAUDE_CODE_MESSAGING_SOCKET, token: $CLAUDE_CODE_MESSAGING_TOKEN, ts}`. Hooks run outside the sandbox, so the hook can write there. Before each send, the runner checks three things:
- the socket's owner uid is the runner's uid, and the socket is not a symlink (`lstat`);
- the socket's pid matches the registry `claude` pid (the basename is `<pid>.sock` on 2.1.308, but that is internal);
- the pid is alive.

**Send:**

```python
import json, os, socket, stat, time, uuid

def wake(fixed_id: str, reason: str, reg: str) -> str:
    rec = json.load(open(f"{reg}/sockets/{fixed_id}.json"))
    st = os.lstat(rec["socket"])
    assert stat.S_ISSOCK(st.st_mode) and st.st_uid == os.getuid()
    wake_id = uuid.uuid4().hex[:12]
    # 1. ledger first, so the hook can verify the id
    with open(f"{reg}/wakes.jsonl", "a") as f:
        f.write(json.dumps({"id": wake_id, "to": fixed_id, "reason": reason,
                            "method": "socket", "ts": time.time()}) + "\n")
    # 2. one fixed, content-free line
    text = f"[factory-wake id={wake_id}] New work is waiting. Call factory_inbox."
    line = json.dumps({"type": "user",
                       "message": {"role": "user", "content": text}}) + "\n"
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(5)
    s.connect(rec["socket"])
    s.sendall(line.encode())  # data ready before connect: 30 s idle-line rule
    s.close()
    return wake_id
```

Leave the auth line out. It is optional on macOS [2], and it is not needed with `crossSessionInbound: "accept"`. Sending it would make the post count as the session's own child [2], and we did not test that path.

**Confirm.** A write that succeeds does not prove delivery, because the inbound check runs after it [2]. The runner waits up to 10 s for the hook to mark the wake id `consumed` in the ledger. It can also see `status: busy` in `claude agents --json` [12]. If neither happens, it moves to E.

**Gate.** Read `claude agents --json` first. If `status` is `waiting` (for example, a permission prompt), do not wake. The Agent is `blocked` (AD-15).

### Exact format: fallback (E)

- **Arm from `Stop` only.** Add this entry to every `--settings` file: `{"type":"command","command":"<runtime>/bin/factory-doorbell <fixed-id>","asyncRewake":true,"timeout":86400}`. Do not arm from `SessionStart`, because of the open startup-blocking bug [13]. The boot prompt goes in at launch (AD-1), so no wake is needed before the first `Stop`.
- **The waiter** (`factory-doorbell`):
  - It takes a `flock` on `registry/doorbell/<fixed-id>.lock` and writes its pid. If the lock is taken, it exits 0 (one waiter per session).
  - It reads lines from `registry/doorbell/<fixed-id>.fifo` and ignores empty reads and EOF. An open-and-close probe produced a false empty wake in our test [1].
  - On a line `[factory-wake id=…] …`, it writes the line to **stderr** and exits 2. Claude shows stderr [3].
  - At 86,000 s it exits 0 by itself, before the timeout kills it silently [1].
- **The runner:** it checks that the pid in the lock file is alive. If it is, the runner writes the line to the FIFO. If not, the doorbell is disarmed, and the runner goes to I.
- **What the receiver sees:** `<task-notification>…hook blocking error from command "Stop…": [factory-wake id=…] …`. The Role skill must say this is a runner wake, not an error.

### Hook classifier (AD-3 and Decision Record rules)

The `UserPromptSubmit` hook classifies each turn by the start of `prompt`:

1. **runner:** the prompt starts with `[factory-wake id=X]`, or it starts with `<task-notification>` and contains `[factory-wake id=X]`, and X is in the ledger and not yet consumed. The hook marks X consumed and records a runner wake in the Agent's Channel.
2. **duplicate:** X is already consumed. Block the prompt (`decision: "block"`) so the turn costs no tokens. This handles A and E firing for the same wake.
3. **forged:** X is unknown. Block the prompt and alert the runner.
4. **Agent:** the prompt starts with `<cross-session-message`. Map `from-name` to a fixed id with `contacts.json`. An unknown sender is a non-Factory session, so block it.
5. **human:** anything else.

### Last resort (I)

Stop the session with the normal shutdown path. Then relaunch the full AD-1 line with `--resume <id>` and the doorbell text as the first prompt. Log it as a `wake-restart`.

## Risks

| Risk | Effect | Mitigation |
|---|---|---|
| The socket body format changes in an update | A fails silently | Smoke test after every upgrade: wake a throwaway session and check that the hook marks it consumed. The E fallback covers the gap. |
| A worktree `.claude/settings*.json` sets `crossSessionInbound: "hold"` or `"refuse"` | A messages are held or dropped [5] | Make those files Protected (AD-9). The confirm timeout moves to E. |
| A doorbell disarms after a long idle | E unavailable | The runner checks the lock pid. It uses A first and I last. |
| `asyncRewake` startup bug [13] | Session start hangs | Arm from `Stop` only |
| Wake framed as "hook blocking error" (E) | The Agent treats it as a failure | The Role skill explains the doorbell |
| Some unsandboxed process (mod, `excludedCommands`, unsandboxed retry) posts to a socket | Spoofed raw wake | The AD-15 settings above, plus the wake-id check in the hook |
| Burst limits [2] | Extra wakes refused | One wake per state change. The doorbell needs no body. |
| Socket path over ~104 bytes when `TMPDIR` is long [7] | Session has no inbox | Keep the default `/tmp/cc-socks`. Do not set a long `CLAUDE_CODE_TMPDIR`. |

## Verified facts (source and date)

| Fact | Status | Source |
|---|---|---|
| A raw socket line wakes an idle interactive session, and the transcript records `origin.kind=peer`, `from=unknown`, `verifiedPeerPid` | verified (local, plus the docs' delivery rule) | [1][2] |
| `UserPromptSubmit` fires for socket posts, idle and mid-turn; the prompt is the raw body | verified (local, plus the docs' list) | [1][3] |
| A raw post cannot set a sender name | verified (local, n=1) | [1] |
| The macOS sandbox blocks Bash from other sessions' sockets by default | verified (local, plus docs) | [1][5] |
| send-keys merges into a User draft and is recorded as human-typed | verified (local, n=1) | [1] |
| One-shot `claude -p` Haiku relay costs $0.0017 and takes 8.9 s | verified (local, n=1) | [1] |
| An `asyncRewake` hook that exits 2 wakes an idle session; a timed-out waiter disarms silently | verified (local, plus docs) | [1][3] |
| The socket path and token are exported to hooks before `SessionStart` | verified (docs, plus local) | [2][4][1] |
| No CLI send command exists in 2.1.308 | verified (local `--help`) | [1] |
| Channels are blocked on Team until an Owner enables them | verified (docs) | [9] |
| An `asyncRewake` hook on `SessionStart` blocks startup | unverified (issue mirror, open) | [13] |

## Remaining unknowns (new research items)

| Id | Question | Why it matters |
|---|---|---|
| R60 | Do sessions with **different `CLAUDE_CONFIG_DIR`s** find each other with `ListAgents` and `SendMessage`? The session registry lives under `$CLAUDE_CONFIG_DIR/sessions/` [1]. | AD-3 depends on it, and so does B. A does not. Test with two logged-in config dirs. |
| R61 | Does the inbox body format stay stable? Is there a documented schema? Ask Anthropic or watch the docs. | A's main weakness |
| R62 | Does the `UserPromptSubmit` `decision: "block"` work on peer-origin and task-notification prompts? | Duplicate and forged wakes are blocked by the classifier |
| R63 | Highest `timeout` accepted for an `asyncRewake` hook, and its memory use over days | How long E stays armed |
| R64 | Does sending the auth token change how a runner post is framed or trusted? | A possible cleaner runner identity |
| R65 | A runner-owned mod (`$.prompt.submit`, `session.receive` with `e.origin.kind`) as a wake and classifier, once mods settle | Might replace both A and E [10] |
| R66 | Does a `FileChanged` hook with `watchPaths` and `asyncRewake` wake an idle session on 2.1.308 (community report on 2.1.163) [14]? | A doorbell that does not disarm |

## Cross-dimension insights

- **Doorbell plus broker makes provenance cheap.** The wake carries no authority. So the only cost of a forged wake is one turn, and the wake-id check catches it. That is why weak sender identity on the socket is acceptable.
- **The two finalists fail in different places.** A fails on messaging changes, inbound settings and burst limits. E fails on hook timeouts and startup bugs. Each covers the other.
- **send-keys fails W1 and W4 for the same reason.** It goes through the human's input box. No guard on idle status can fix that.

## Source appendix

| # | Supports | Publisher | Pub date | Accessed | Confidence |
|---|---|---|---|---|---|
| [1] | Local experiments A1–A4, B1, D1, S1, E1 and the timeout test; `--help`; registry layout | Local tests by the research lead (throwaway `tmux -L r20`, Claude Code 2.1.308, Haiku 5.5). Digest kept in the session scratchpad. | 2026-10-30 | 2026-10-30 | high (several tests n=1) |
| [2] | Inbox socket, env var, auth line, inbound rules, delivery, limits | [Anthropic — Cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging) | undated (live) | 2026-10-30 | high |
| [3] | `asyncRewake` wakes an idle session; `UserPromptSubmit` fires on peer messages; timeouts | [Anthropic — Hooks reference](https://code.claude.com/docs/en/hooks) | undated (live) | 2026-10-30 | high |
| [4] | `CLAUDE_CODE_MESSAGING_SOCKET` and `_TOKEN` | [Anthropic — Environment variables](https://code.claude.com/docs/en/env-vars) | undated (live) | 2026-10-30 | high |
| [5] | Sandbox Unix-socket defaults; `crossSessionInbound` precedence | [Anthropic — Settings reference](https://code.claude.com/docs/en/settings-reference) | undated (live) | 2026-10-30 | high |
| [6] | Unix sockets as a sandbox escalation path | [Anthropic — Sandboxing](https://code.claude.com/docs/en/sandboxing) | undated (live) | 2026-10-30 | high |
| [7] | Inject recipe in the debug log; hidden `--messaging-socket-path`; peer-message rules in the prompt | Claude Code 2.1.308 binary and debug log (local) | 2026-10-22 build | 2026-10-30 | medium (internal) |
| [8] | Messaging change history; `asyncRewake` fix; mods added in 2.1.287 | [Anthropic — Claude Code CHANGELOG](https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md) | to 2.1.314 | 2026-10-30 | high |
| [9] | Channels research preview; Team block; dev flag | [Anthropic — Channels](https://code.claude.com/docs/en/channels) | undated (live) | 2026-10-30 | high |
| [10] | Mods `$.prompt.submit`, `$.session.send`, `session.receive` origin | [Anthropic — Mods API](https://code.claude.com/docs/en/plugins/mods/api) | undated (live) | 2026-10-30 | high |
| [11] | Mods are not sandboxed; on by default from 2.1.287 | [Anthropic — Mods overview](https://code.claude.com/docs/en/plugins/mods) | undated (live) | 2026-10-30 | high |
| [12] | `claude agents --json` status `busy`, `waiting` or `idle` | [Anthropic — Agent view](https://code.claude.com/docs/en/agent-view) | undated (live) | 2026-10-30 | high |
| [13] | An `asyncRewake` hook on `SessionStart` blocks startup (2.1.246; related report on 2.1.299) | [claudeissues.com mirror of #89960](https://claudeissues.com/issue/89960-asyncrewake-blocks-session-startup-instead-of-running-in-background-docs-say-imp) | 2026-08-27 | 2026-10-30 | medium |
| [14] | Community: a Stop hook cannot wake an idle session (2.1.163); a `FileChanged` hook can | [pi-shell-acp raw-async-delivery README](https://cdn.jsdelivr.net/npm/@junghanacs/pi-shell-acp@0.11.1/scripts/raw-async-delivery/README.md) | 2026-06 (approx.) | 2026-10-30 | low (older version; contradicted by [1][3]) |
| [15] | Prior: cross-session `SendMessage` is on by default; bypass-mode hold; names not unique | [review-versions.md](../reviews/review-versions.md) F3, F4 | 2026-10-29 | 2026-10-30 | high |
| [16] | Prior: send-keys broke in 2.1.119; Enter-retry loops | [runner-tradeoffs.md](runner-tradeoffs.md) Q5, sources [15][16] | 2026-10-29 | 2026-10-30 | medium |

## Staleness map

| Claim | Class | Pub | Re-check by |
|---|---|---|---|
| Socket body format `{"type":"user","message":…}` | versions | 2026-10 | 2026-11-30 |
| `asyncRewake` idle wake and startup bug | versions | 2026-10 | 2026-11-30 |
| Sandbox Unix-socket default | versions | 2026-10 | 2026-11-30 |
| Channels Team block | ecosystem | 2026-10 | 2027-04-30 |
| Mods maturity | ecosystem | 2026-10 | 2027-04-30 |

The earliest re-check date is **2026-11-30**. This is a selection report. Refresh it before acting if it is more than two quarters old. Re-run the A and E smoke tests after every Claude Code upgrade.
