# Digest — D1 Claude Code: AskUserQuestion and waiting on a human, round 1, assistant 2

Scope: docs pages are live and undated (current release, changelog head about 2.1.333); the Factory pins 2.1.308. Each claim names the version it needs from the official changelog. Pages: https://code.claude.com/docs/en/<page>, Anthropic, accessed 2026-12-06. Raw copies: `imports/claude-code-docs/`.

## Findings

### AskUserQuestion
- Built-in tool, 1–4 multiple-choice questions, 2–4 options each; "Permission required: No"; "Questions stay open until you answer them by default." — tools-reference — high
- "`AskUserQuestion` is not currently available in subagents spawned via the Agent tool." — agent-sdk/user-input — high
- `askUserQuestionTimeout` (`60s`, `5m`, `10m`): on expiry the dialog closes, submits selected options, and "tells Claude you may be away from your keyboard, so Claude proceeds on its own judgment and can re-ask later"; user/managed settings or `--settings`; the timer stops "while your terminal reports that its window is focused"; not applied in background sessions, screen-reader mode, Remote Control; since 2.1.200 no auto-continue by default — tools-reference, settings-reference, changelog 2.1.200 — high. Unverified: whether a tmux pane reports focus.
- A bare tool name in a deny rule removes the tool from context: "As a deny rule, both forms remove the tool from Claude's context" (permissions); "A bare tool name removes the matching tools from Claude's context" (cli-reference); so `permissions.deny: ["AskUserQuestion"]` or `--disallowedTools AskUserQuestion` hides it; `--tools` without it also removes it — permissions, cli-reference — high (general rule; no AskUserQuestion-specific test found)
- PreToolUse `permissionDecision: "deny"` + `permissionDecisionReason` "blocks the tool call, and shows Claude the reason"; the model sees the reason as the tool result and continues; exit 2 + stderr the same — hooks#pretooluse — high. For a `type: "prompt"` PreToolUse hook the turn ends by default; `continueOnBlock: true` feeds the reason back — hooks-guide — high
- PreToolUse can answer AskUserQuestion: `permissionDecision: "allow"` + `updatedInput: {questions, answers}`; since 2.1.85 ("PreToolUse hooks can now satisfy `AskUserQuestion`… enabling headless integrations") — hooks, changelog 2.1.85 — high
- Headless `-p` manual mode denies AskUserQuestion "even when an allow rule matches"; `dontAsk` mode denies it — headless, permissions#modes — high
- `--permission-prompts none` (print mode, 2.1.259+): removes tools that need a person, "such as `AskUserQuestion`" — headless — high
- `permissions.denyInsteadOfPrompting: true` denies a call that would wait on a prompt and the turn continues "in terminal sessions, subagents and teammates"; needs 2.1.319+, NOT in pinned 2.1.308 — settings-reference, changelog 2.1.319 — high. Unverified: whether it covers the AskUserQuestion dialog.
- `--channels` disables AskUserQuestion (2.1.83); before 2.1.69 a skill `allowed-tools` entry auto-allowed it with empty answers (fixed); since 2.1.321 `-p`/SDK deny a host answer setting `afkTimeoutMs` — changelog — high

### Agent SDK and headless
- `canUseTool`: allow with `updatedInput {questions, answers}` (optional free-form `response`), or deny with `message` ("Claude sees this message and may adjust its approach"); "The callback can stay pending indefinitely"; for long waits use a PreToolUse `defer`; a `tools` array without AskUserQuestion disables it — agent-sdk/user-input — high
- `--permission-prompt-tool mcp__<server>__<tool>` answers permission prompts in non-interactive mode, waits up to `MCP_TIMEOUT` (30 s); cannot approve tools marked as requiring user interaction (2.1.199+) — cli-reference — high. Unverified: AskUserQuestion answers through it.
- Deny rules, mode and allow rules are checked before `canUseTool`; a PreToolUse hook sees every call — agent-sdk/user-input — high

### Detecting a session that waits on a human
- Notification hook fields `message`, `title`, `notification_type`: `permission_prompt` about 6 s (each keystroke defers it); `idle_prompt` about 60 s after Claude finishes, no typing, no background agent (fixed 2.1.288); `elicitation_dialog` about 6 s; `agent_needs_input` background sessions with agent view open; exit code/output ignored (signal only); `PermissionRequest` hook for an immediate permission signal — hooks#notification — high. Unverified: which type an open AskUserQuestion dialog fires.
- `claude agents --json` (2.1.145+; `waitingFor` 2.1.162+; `--all`/`state`/`id` 2.1.169+): `kind`, `pid`, `status` (`busy`/`waiting`/`idle`), `waitingFor` (`permission prompt`, `input needed` = "a question from Claude or an MCP server's input request", `sandbox request`, `worker request`, `dialog open`); background `state` (`working`/`blocked`/`done`/`failed`/`stopped`); "the supported way to read session state from outside Claude Code." — agent-view — high
- A plain-text question is not `blocked`: "A session that finished its turn and is waiting for your next instruction reads `done`, not `blocked`."; "A session that ended its turn by asking you a question counts as waiting for your next message." — agent-view — high

### Plain-text question at turn end
- Stop hook input: `last_assistant_message` (2.1.47+), `stop_hook_active`, `background_tasks`, `session_crons`; use `last_assistant_message` because the transcript "isn't guaranteed to include the final message at Stop time"; continue with `{"decision":"block","reason":...}` or exit 2; `hookSpecificOutput.additionalContext` also continues; cap of 8 consecutive continuations, `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` — hooks#stop-input, hooks#stop-decision-control — high
- Prompt-based Stop hook (`type: "prompt"`): `ok:false` + `reason` keeps Claude working, `impossible:true` allows the stop; documented example "Check if all tasks are complete" — hooks-guide — high for mechanism; question-detection use is inference

### Community (secondary)
- AskUserQuestion in `-p` until 2.1.185, removed later (claudeissues.com/issue/77994, mirror) — low
- Python SDK headless resolved AskUserQuestion with empty answers, closed 2026-05-26 (claudeissues.com/issue/50728) — low
- `-p --output-format stream-json`: the model continues past its own question (claudeissues.com/issue/64265) — low

## Leads
- hooks#defer-a-tool-call-for-later; permission-modes "require user interaction" list; errors#permission-prompt-tool result schema; GitHub issues #77994, #64265, #50728, #10258 on github.com; coder/mux PR #3336 (prior art); VM test with 2.1.308: `--disallowedTools AskUserQuestion` in an interactive tmux session and `claude agents --json` `waitingFor` for an open dialog.

## Looked for, not found
- Official Stop-hook example detecting a question; which Notification type an open AskUserQuestion fires; whether `denyInsteadOfPrompting` covers AskUserQuestion; `--permission-prompt-tool` answering AskUserQuestion; tmux focus and the timeout; exact model-visible wording when removed by a bare deny.
