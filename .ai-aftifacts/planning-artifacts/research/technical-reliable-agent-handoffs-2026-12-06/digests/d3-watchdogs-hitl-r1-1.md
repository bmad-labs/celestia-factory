# Digest — D3 watchdogs, liveness and async HITL, round 1, assistant 1

All pages accessed 2026-12-06; none showed a publish date. H = quoted primary doc, M = mirror/secondary, L = indirect.

## Findings

### Supervision (Erlang/OTP)
- Restart strategies `one_for_one` (default), `one_for_all`, `rest_for_one`, `simple_one_for_one`; more than `intensity` restarts in `period` seconds → supervisor kills all children and exits `shutdown`; defaults intensity 1, period 5; budgets multiply across levels — https://www.erlang.org/doc/system/sup_princ.html — Erlang/OTP — H
- Child restart types `permanent` / `transient` / `temporary`; shutdown signal then kill after timeout (5000 ms workers, `infinity` supervisors) — same — H
- Unverified belief (not retrieved): an OTP supervisor sees exits only, not a hung live process; liveness needs a heartbeat or deadline.

### Stuck and idle detection in agent platforms
- OpenHands SDK `StuckDetector`: same action→same observation ≥4; same action→error ≥3; ≥3 agent messages with no user input ("monologue"); alternating pairs ≥6 cycles ("ping-pong"); repeated context-window errors; on by default (`stuck_detection=True`), `conversation.stuck_detector.is_stuck()`; "can automatically halt execution"; recovery action not named — https://docs.openhands.dev/sdk/guides/agent-stuck-detector — OpenHands — H
- Thresholds now configurable (`openhands/sdk/conversation/stuck_detector.py`); example raises `action_observation` to 10 for polling loops — https://github.com/OpenHands/software-agent-sdk/issues/762 — M (via search summary)
- Claude Code hooks (docs show ≥ v2.1.317): `Notification` `idle_prompt` fires "about 60 seconds after Claude finishes responding", only if the user has not typed since and no background agent is running, not during a usage-limit wait; `permission_prompt` and `elicitation_dialog` after about 6 s of waiting; `agent_needs_input` (background session waiting while agent view is open); `agent_completed`; `quota_auto_resume_fired` / `_stale` / `_disabled` — https://code.claude.com/docs/en/hooks — Anthropic — H
- `Stop` exit 2 or `decision:"block"` sends Claude back to work; input `stop_hook_active` is true when already continuing from a stop hook; docs: check it "to avoid blocking on a condition that will never resolve"; `StopFailure` on API error with matchers `rate_limit`, `authentication_failed`, `billing_error`, `server_error`, `unknown`, ignores exit codes; `TeammateIdle` exit 2 keeps a teammate working — same — H
- Claude Code agent teams (experimental) limits: a stopping teammate notifies the lead with its final answer (or error text); "Teammates may stop after encountering errors instead of recovering"; "Task status can lag: teammates sometimes fail to mark tasks as completed, which blocks dependent tasks"; the lead can stop early; `/resume` does not restore in-process teammates; "Letting a team run unattended for too long increases the risk of wasted effort." — https://code.claude.com/docs/en/agent-teams — Anthropic — H
- GitHub Copilot coding agent on Actions: hard 59-minute session limit that "cannot be extended or bypassed" — https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent — GitHub — H
- SWE-agent `max_requeries` (default 3) caps re-asks after format error, blocked action, bash syntax error — https://swe-agent.com/latest/reference/agent_config/ — H (this field only)

### Asynchronous human-in-the-loop
- LangGraph `interrupt()`: state saved via checkpointer keyed by `thread_id`, payload returned in `__interrupt__`; the graph "waits indefinitely" with nothing blocking; resume with `Command(resume=value)`; the node re-runs from its start, so pre-interrupt side effects must be idempotent; bare `try/except` can swallow it; production needs a durable checkpointer — https://docs.langchain.com/oss/python/langgraph/interrupts — LangChain — H
- OpenAI Agents SDK: `needs_approval` tool pauses the run; `RunResult.interruptions` holds `ToolApprovalItem`; persist with `result.to_state().to_json()`, resume with `RunState.from_json`, `state.approve()`/`reject()`, `Runner.run(agent, state)`; keep snapshots server-side and authenticated, atomic transition to stop double resume; "Approval ... does not guarantee exactly-once execution" → idempotency keys and version marker — https://openai.github.io/openai-agents-python/human_in_the_loop/ — OpenAI — H
- Temporal messages: a Signal is an "asynchronous write", sender gets no response, clients "don't depend on the Worker being available", recorded as `WorkflowExecutionSignaled`; Update is synchronous and validated; Query is a read; `workflow.wait_condition(lambda: self.approved)` with optional timeout — https://docs.temporal.io/encyclopedia/workflow-message-passing ; https://docs.temporal.io/develop/python/message-passing — Temporal — H
- HumanLayer `@hl.require_approval()` "halts execution until the human approves or rejects", `hl.human_as_tool()`; async/webhook status conflicting — https://humanlayer.dev/docs/core/require-approval ; https://github.com/gptenv/humanlayer — M

## Assistant synthesis (inference)
- Two separate stall signals: liveness (turn ended / session waiting: `Stop`, `StopFailure`, `Notification` idle_prompt, permission_prompt) and progress (no repeat loops, wall-clock deadline).
- Bound restarts with an intensity/period limit, then escalate to a human.
- Human input: persist a question record, end the turn without blocking, resume through a durable message; idempotent side effects before the pause.

## Leads
- OpenHands `stuck_detector.py` source; Claude Code agent-view page for `agent_needs_input` / `agent_completed`; SWE-agent cost and execution timeouts; "12-factor agents" Factor 7; Copilot "Managing agent sessions".

## Looked for, not found
- Devin, Cursor background agents, Bedrock AgentCore, Google agent platform stall mechanisms (budget spent); upstream OpenHands source (404); Temporal wait_condition worker slot; Copilot human-input mechanism; HumanLayer async status.
