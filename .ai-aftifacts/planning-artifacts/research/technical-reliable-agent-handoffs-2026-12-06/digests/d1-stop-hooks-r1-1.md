# Digest — D1 Claude Code Stop hooks and idle wake, round 1, assistant 1

Docs and CHANGELOG describe Claude Code 2.1.337 (current); the Factory pins 2.1.308; fixes after 2.1.308 are marked. Sources: https://code.claude.com/docs/en/hooks, https://code.claude.com/docs/en/env-vars, https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md — Anthropic — accessed 2026-12-06. Raw copies: `imports/claude-code-docs/hooks.md`, `imports/claude-code-docs/CHANGELOG-2.1.337.md`.

## Findings

### Stop and SubagentStop contract
- Stop input: common fields plus `stop_hook_active`, `last_assistant_message`, `background_tasks`, `session_crons`; "The `stop_hook_active` field is `true` when Claude Code is already continuing as a result of a stop hook." — hooks — high
- Use `last_assistant_message`: "the transcript file isn't guaranteed to include the final message at Stop time on all versions"; "The transcript file is written asynchronously and may lag."; field since 2.1.47 — hooks, CHANGELOG — high
- `background_tasks` (`id`, `type`, `status`, …; types `shell`, `subagent`, `monitor`, `workflow`, `teammate`, `cloud session`, `MCP task`) and `session_crons`; purpose "distinguish 'session is done' from 'session is paused waiting for background work to wake it back up'"; since 2.1.145 — high
- SubagentStop input adds `agent_id`, `agent_type`, `agent_transcript_path`; with `SubagentHandback` (2.1.271+) the report is in that tool's `tool_input.message` — high
- Block: `decision: "block"` + `reason` ("Tells Claude why it should continue"); `hookSpecificOutput.additionalContext` "Non-error feedback for Claude. The conversation continues so Claude can act on it" (2.1.163+); exit 2 + stderr "routes the same way as `reason`" — the model sees the reason and keeps working in the same turn — high
- `continue: false` beats exit 2 on Stop/SubagentStop ("so Claude or the subagent ends its turn"); `stopReason` shown to the user; `suppressOutput` "Has no effect" — high
- Exit codes: valid JSON + 0 applies; invalid JSON + 0 or other non-2 → non-blocking error; exit 2 → blocking, stderr is the reason — high
- Stop "Does not run if the stoppage occurred due to a user interrupt. API errors fire StopFailure instead."; StopFailure (2.1.78) has no decision control; `Interrupt` hook only from 2.1.335 — high — a turn ending on an API error cannot be blocked
- SubagentStop block works the same ("The subagent receives that text.") — high
- Prompt or agent Stop hooks answer `{ "ok": false, "reason": ... }` and Claude "receives the reason and continues working"; `/goal` is a built-in prompt-based Stop hook — high

### Loop protection, timeouts, errors
- "Claude Code applies an 8-consecutive-continuation cap: after stop hooks have continued the turn eight times in a row, Claude Code overrides the next block and ends the turn. The count of consecutive continuations resets each time Claude calls a tool."; `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` (default 8, "Set to `0` to disable the cap"); since 2.1.143 — high
- Timeouts fail open: defaults 600 s command/http/mcp_tool, 30 s prompt, 60 s agent; a timed-out hook's output is discarded, so a Stop turn ends — high
- Errors fail open; `onFailure: "block"` (2.1.295+) "has no effect on Stop, SubagentStop, TaskCompleted, and TeammateIdle hooks"; missing-script guard turns exit 2 into non-blocking; recommended: print `decision: "block"` JSON and exit 0 — high
- Parallel hooks; several `additionalContext` values all reach Claude — high

### Bugs relative to the pinned 2.1.308
- Still present on 2.1.308 (fixed later): 2.1.311 SubagentStop firing about twice a minute per running subagent; 2.1.327 failing SubagentStop in background agents showed nothing; 2.1.331 transcript last reply missed (Desktop); 2.1.332 freeze with a large log when a hook blocks; 2.1.333 `asyncRewake` hook exiting 2 repeatedly woke Claude endlessly (cap 8 added) — issue #96148 about 30 forced wakes — CHANGELOG — high
- Fixed before 2.1.308: 2.1.288 `idle_prompt` firing with background agents running (#93672); 2.1.287 asyncRewake missing-script loop; 2.1.290 async Stop hook path-with-space loop; 2.1.275 SubagentStop empty agent type; 2.1.259 blocking Stop hook lost reasoning and cache; 2.1.78 API-error stop-hook loop — high
- #29881 "Stop hook not fired when Claude stalls mid-turn after tool result (silent tool stop)" — closed NOT_PLANNED 2026-05-01, no fix entry — medium
- #85603 OPEN "Typed input queued mid-turn is silently dropped at turn end" (2.1.220/2.1.226, tmux automation) — medium — relevant to send-keys injection
- #82249 / #83365 / #85917 / #86569 / #92716 SubagentStop edge cases (background, additionalContext not reaching subagent, structured output discarding block, TaskStop) — medium/low
- #113455, #113559, #103443 (OPEN): prompt Stop gates re-prompt many times when blocked by something outside the agent (one report about 570 re-prompts, 274M cache-read tokens); no "blocked on user" state; the cap resets on every tool call — medium

### Idle signals and waking an idle session
- `idle_prompt` Notification: about 60 s after Claude finishes, only if no typing and no background agent; Notification exit code/stderr ignored, no decision control — signal only — high
- TeammateIdle (agent teams): exit 2 / `decision:"block"` keeps a teammate working — high
- Async hooks deliver on the next turn; "If the session is idle, the response waits until the next user interaction. Exception: an `asyncRewake` hook that exits with code 2 wakes Claude immediately even when the session is idle."; `timeout` enforced; killed at `-p` teardown — the only documented hook path that starts a turn in an idle session; no loop cap on 2.1.308 — high
- `initialUserMessage` (SessionStart) only in `-p` — high
- Channels (research preview): `notifications/claude/channel` events queue and arrive as `<channel>`; "Claude Code doesn't acknowledge notifications ... drops the events silently"; auth limits; may change; #111820 (OPEN, 2.1.311) injected into an idle interactive session in under 10 s — medium

### Assistant answer
- A Stop hook can force more work, but cannot guarantee the next action: it fails open on 8 blocks with no tool call (unless cap 0), timeout/crash/invalid JSON, user interrupt or API error (StopFailure), and the #29881 silent stall. An outside check (idle signal or poll) plus a re-prompt path is still needed. The hook can verify the action from the orchestrator's own records or `last_assistant_message`.

## Leads
- hooks "Exit code 2 behavior per event", prompt hook `continueOnBlock`; CHANGELOG 2.1.309–2.1.337 before an upgrade; issue #112859; Monitor / `session.state` mods event (2.1.333); a VM test of Stop-hook behavior on 2.1.308.

## Looked for, not found
- A fix for #29881; a way for `idle_prompt` to inject a turn; a 2.1.308 docs snapshot; `-p` vs interactive Stop differences beyond async teardown and `initialUserMessage`.
