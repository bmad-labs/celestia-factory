---
title: 'technical research: reliable Agent handoffs in the Celestia Factory'
type: 'technical'
topic: 'How the Factory guarantees the next step after an Agent turn, and stops an Agent from asking the User in its pane'
decision: 'Which mechanism, or mix, makes every Agent turn end in a next step or a visible failure with an owner'
source: 'native run (6 assistants, round 1), digests in digests/, raw Claude Code docs in imports/claude-code-docs/'
status: complete
claims_verified: 8
claims_unverified: 1
preset: 'deep'
validation: 'normal'
created: '2026-12-06'
updated: '2026-12-06'
---

# technical research: reliable Agent handoffs in the Celestia Factory

**Decision this research serves:** which mechanism, or mix of mechanisms, makes every Agent turn end in a
next step or a visible failure with an owner. Hard rule from the User: the Factory never stops silently.

## Executive summary

**Do this:** move every "what happens next" decision out of the model and into the runner, then add two
nets under it. No single control meets the no-silent-stop rule alone; four layers together do.

1. **The runner owns the transitions.** An Agent's turn produces a typed outcome through a `celestia`
   command (a state move, a result, a message, an Escalation). The runner, not the model, maps that outcome
   to the next Agent and rings it. The vendor guides read recommend code-owned workflows for well-defined
   steps, and keep model-driven control for open-ended work [10][12][13][14][15][16].
2. **A turn-end contract at the `Stop` hook.** At each turn end, the hook asks the runner: "did this
   session record an outcome since its turn began?" If not, it blocks the stop with a reason that names the
   allowed next moves. Claude Code feeds that reason back and the model continues in the same turn [1].
   This catches most skips at the source, for almost no cost.
3. **An obligation ledger with a supervisor sweep: this is the guarantee.** Every record that opens work
   (a claim, a build result, a pass, a message that asks for a reply) opens a ledger row with a deadline.
   Every record that settles it closes the row. A runner loop re-rings an overdue row up to a cap, then
   writes one visible failure with an owner (a health problem, then an Escalation) [18][19]. This catches
   every case where layers 1 and 2 fail open.
4. **The User is reachable only through GitHub.** Remove `AskUserQuestion` from every Agent's context with
   a bare deny rule, not only a `PreToolUse` deny [3]. Let the `Stop` hook send a turn that ends in a
   plain-text question to the User back to the model, with "ask Agent X, or open an Escalation". Every
   Escalation already has a deadline and a default, like a durable signal raced against a timer [21][22][23].

**Why layer 3 is required:** a `Stop` hook fails open. It gives up after 8 blocks in a row with no tool
call between them [1][2]. A timed-out or crashed hook renders no decision [1]. A turn that ends on an API
error fires `StopFailure`, which cannot block [1]. A GitHub issue, closed as not planned with no fix, reports
turns that stall with no `Stop` event at all [7]. Only a check outside the session sees all of these.

**Biggest caveat:** no source measures the effect of stop hooks or mandatory handoffs on premature
termination [17][29]. The case for the layers is architectural, not measured. The Factory's own journey runs
are the measurement: R10 and R21 are the "forgot the next step" shape, and the two MAST termination
modes add up to about 18.6 % of the failures MAST annotated (12.4 + 6.2, our sum) [17].

## Requirements frame

| Gate or weight | Kind | Source |
| --- | --- | --- |
| G1 No silent stop: every turn end leads to a next step or a visible failure with an owner | hard gate | the User, 2026-12-06 |
| G2 Works on Claude Code 2.1.308 interactive sessions in tmux | hard gate | project pin |
| G3 No new runtime dependency; `shared/domain/` stays standard library (D18) | hard gate | reliability spec Constraints |
| W1 Catches the failure at its source (cheap, fast) | weight 3 | User report: R10, R21 |
| W2 Token and wall-clock cost | weight 2 | budget guard |
| W3 Build effort in the current runner | weight 2 | MVP-first rule |
| W4 Every stop is visible and attributed | weight 3 | G1 |

## Claude Code controls (dimension 1)

**The `Stop` hook can force more work.** It receives `stop_hook_active`, `last_assistant_message`,
`background_tasks` and `session_crons` [1]. Returning `{"decision":"block","reason":"…"}` or exit 2 with
stderr makes Claude "receive the reason" and continue in the same turn [1]. `continue: false` overrides a
block and ends the turn [1]. Use `last_assistant_message`, because "the transcript file isn't guaranteed to
include the final message at Stop time" [1]. A prompt or agent `Stop` hook can judge the stop with a model
(`ok:false` + `reason`) [1].

**It fails open, by design.** Claude Code "applies an 8-consecutive-continuation cap"; the count "resets
each time Claude calls a tool", and `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` changes it (from 2.1.143) [1][2]. A
hook that hits its timeout (600 s for a command hook) is discarded [1]. `onFailure: "block"` "has no effect
on Stop, SubagentStop, TaskCompleted, and TeammateIdle hooks" [1]. `Stop` "does not run if the stoppage
occurred due to a user interrupt. API errors fire StopFailure instead", and `StopFailure` has no decision
control [1]. Issue #29881 reports a mid-turn stall with no `Stop` event, closed as not planned with no fix
[7]. Gates that the agent cannot satisfy loop many times: one report counts about 570 re-prompts [8].

**Waking an idle session.** `Notification` `idle_prompt` fires about 60 s after a turn ends; it is a
signal only, with no decision control [1]. The only documented hook path that starts a turn in an idle
session is an `asyncRewake` hook that exits 2, and on 2.1.308 it has no loop cap (the cap came in 2.1.333)
[1][2]. The Factory already wakes Agents through its own messaging socket, so it needs neither. Typed
input sent into a pane mid-turn can be dropped at the turn end (an open issue measured on tmux automation) [9],
so a pane nudge is never a delivery guarantee.

**Asking the User.** A bare tool name in a deny rule "removes the tool from Claude's context", in
`permissions.deny` or `--disallowedTools` [3]. A `PreToolUse` deny instead "blocks the tool call, and shows
Claude the reason", so the model still tries the tool first [1]. `PreToolUse` can also answer
`AskUserQuestion` with `updatedInput` (from 2.1.85) [1][2]. `permissions.denyInsteadOfPrompting` denies any
call that would wait on a prompt, but it needs 2.1.319, newer than the pin [5][2]. `claude agents --json`
shows `status: waiting` with `waitingFor: input needed` for an open question, and it is "the supported way
to read session state from outside Claude Code" [4]. A plain-text question does not show there as a question: "A
session that finished its turn and is waiting for your next instruction reads `done`, not `blocked`" [4]
(that a question looks like a finished turn is our inference). The `Stop` hook's `last_assistant_message` is
the reliable place to read it, because the transcript may lag [1].

**Agent teams have the same failure.** Anthropic's own docs say "Task status can lag: teammates sometimes
fail to mark tasks as completed, which blocks dependent tasks", and "Teammates may stop after encountering
errors instead of recovering" [6].

## Orchestration patterns (dimension 2)

**Vendor consensus: code owns known steps.** Anthropic: "Workflows are systems where LLMs and tools are
orchestrated through predefined code paths", and they "offer predictability and consistency for
well-defined tasks" [10]. Microsoft: use a workflow when "The process has well-defined steps" or "Multiple
agents or functions must coordinate" [15]. OpenAI: orchestrating via code "makes tasks more deterministic
and predictable", and every run loop needs exit conditions such as "a certain structured output, errors, or
reaching a maximum number of turns" [12][13]. LangGraph's router shows the shape: the model returns a typed
value, and code moves along the edge [14]. Salesforce: "a deterministic exit despite probabilistic
internals" for high-stakes paths, after prompt-only control failed [16] (medium confidence, vendor post).
Anthropic's production multi-agent system adds that "Agents are stateful and errors compound", and fixed it
with "deterministic safeguards like retry logic and regular checkpoints" [11].

**A model handoff is still a model choice.** An OpenAI handoff makes the specialist "the active agent"
only if the model calls it [12]. Nothing in a model-driven handoff guarantees the call; the guarantee comes
from the loop that owns the exit condition (assistant inference from [12][13]).

**Durable-execution engines never detect "forgot to emit".** They avoid it: workflow code owns the next
step, and the only open-ended thing is a wait raced against a durable timer with an explicit timeout branch
(Temporal `wait_condition(..., timeout=...)` [22], Azure `WhenAny(event, timer)`, Inngest `waitForEvent`
with reject, approve, escalate or re-notify branches [23]). Temporal also warns that a tool call retried after a
Worker crash needs an idempotency key [21]. Human input follows the same rule: LangGraph's `interrupt()` saves state and
"waits indefinitely" with nothing blocked, and the node re-runs on resume [24]; the OpenAI Agents SDK
persists a paused run and warns that approval "does not guarantee exactly-once execution" [25].

**The ledger pattern without an engine.** Azure's Scheduler Agent Supervisor keeps a per-step state and a
complete-by time; a supervisor scans for steps past complete-by, retries below a failure count, and above it
sets `Error` and "raises an event that alerts an operator"; the scheduler "must ignore any late response"
[18]. AxonIQ's deadline guide does the same with no timers: an opening event inserts a row, "Every way the
work can settle removes the row", a sweep acts on overdue rows, and a late command "simply finds nothing to
do" [19]. Both fit append-only JSONL records. The outbox pattern adds one caution: a developer can "forget
to publish a message after updating the database", so the obligation must come from the same record write
as the state change [20].

## Failure evidence and liveness (dimension 3)

**The failure is common and structural.** MAST (1,642 traces from 7 frameworks; κ = 0.88 in its annotation study): "Unaware of
termination conditions" 12.4 %, "Premature termination" 6.2 %, "Fail to ask for clarification" 6.8 % [17].
The authors write that "many MAS failures arise from the challenges in organizational design and agent
coordination", and better models alone "will be insufficient" [17]. TheAgentCompany shows the exact R10
shape: an agent asked a colleague whom to contact next, then "decides to not follow up with her, and
prematurely considers the task accomplished" [28].

**Prompt fixes help, but not reliably.** On ChatDev, better role specs gave +9.4 % and a verification step
+15.6 %, but "the effectiveness of these methods is not consistent" [17]. A separate study found that harness
changes also move early stopping: planning cut no-edit endings from 68.6 % to 27.8 % for a 30B model [29].

**Asking the human.** Ask behaviour varies widely by model: Claude Sonnet 4.5 asked in 23 % of sessions
[31], and over-clarification ranged from 0.08 to 0.38 by model [30]. A question late in a trajectory is
worth nothing: 0.39 pass@3 at 70 % against 0.40 with no question [31]. No study measured routing a question
to a human instead of a peer agent; this gap is the Factory's own failure (b).

**Liveness needs two signals.** OTP supervisors bound restarts with `intensity` and `period`, then give up
upward [26]. OpenHands stops loops with a stuck detector (same action and observation 4 times, ping-pong 6
cycles, monologue 3 messages) [27]. A process-alive check is not enough; progress needs its own signal
(assistant inference from [26][27]).

## Cross-dimension insights

- **Every mechanism the model controls can be skipped by the model; every mechanism a hook controls fails
  open.** Only the runner loop is outside both. So the guarantee must live in the runner (ledger and sweep),
  and hooks and prompts are there to make the guarantee rarely needed.
- **The Factory already has three of the four parts.** It has typed outcomes (`celestia` commands with
  records), a wake path (inbox item plus socket ring), and a health digest with deadlines
  (`busy_no_progress_min`, `build_pr_wait_min`). What it lacks is one general rule: "every opened
  obligation has an owner and a deadline". R12 shows the digest only catches the shapes someone listed.
- **The User question and the silent stop are one failure.** Both are a turn that ends without a Factory
  outcome. One `Stop`-hook contract ("end your turn with an outcome") covers both, and the ledger catches
  what slips past.

## Option matrix

Scores 1 (poor) to 5 (strong). Weights from the frame. A failed gate disqualifies.

| Option | G1 | G2 | G3 | W1 ×3 | W2 ×2 | W3 ×2 | W4 ×3 | Weighted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A Skill and prompt text only | fail | pass | pass | 2 | 5 | 5 | 1 | out |
| B `Stop`-hook turn-end contract only | fail (fails open) | pass | pass | 5 | 4 | 4 | 2 | out |
| C Runner owns transitions only | fail (a skipped outcome still stalls) | pass | pass | 4 | 5 | 3 | 2 | out |
| D Obligation ledger and supervisor sweep only | pass | pass | pass | 2 | 3 | 3 | 5 | 6+6+6+15 = 33 |
| E Workflow engine (Temporal, Restate, DBOS) | pass | pass | fail (new dependency) | 3 | 3 | 1 | 5 | out |
| **F C + B + D + GitHub-only User channel** | **pass** | **pass** | **pass** | **5** | **4** | **3** | **5** | **15+8+6+15 = 44** |

**Pick: F.** **Runner-up: D alone.** D meets the rule but finds each skip only after its deadline, so a run
gets slower. It wins only if the hook work is blocked, for example if a VM test shows that the 2.1.308 `Stop`
hook does not behave as the current docs say.

**Strongest argument against F:** it adds a second source of truth (the ledger) beside the run states, so
a bug in the ledger could raise false alarms or hide a real stall. Hedge: build the ledger as a
projection of the existing records that can be rebuilt from them, as AxonIQ's pending rows are inserted and
removed by event handlers and rebuilt on replay [19].

**Cheapest reversibility hedge:** build layer 3 (the ledger) first. It is pure runner code with no Claude
Code coupling, and it makes every other layer's misses visible from day one.

## Recommendations

1. **Make the obligation ledger the guarantee** (architecture spine, a new AD or an AD-12 amendment).
   Each opening record kind names its settling record kinds, its owner and its deadline, in one table in the
   design package. A runner loop derives open rows from the records, re-rings an overdue owner up to a cap,
   then writes one health problem and, after a second deadline, one Escalation. This replaces R12's
   hand-listed digest checks. Confidence: high for the pattern [18][19], medium for the fit (assistant
   inference).
2. **Give every Role turn a turn-end contract** (`05-claude-code-integration/hooks.md`, every Role, not
   only Dev). The `Stop` hook asks the runner whether the session recorded an outcome since its turn began.
   If not, and `stop_hook_active` is false or the block count is under 3, it blocks with a reason that lists
   the Role's allowed next moves. Keep the 8-block cap; never set it to 0, because an unsatisfiable gate
   loops for hundreds of turns [8]. Confidence: high for the mechanism [1], medium for 2.1.308 behaviour
   (docs describe 2.1.337).
3. **Keep moving transitions into the runner** (Stories 9.15-9.18 already start this: the review request,
   the fix-loop `building` move, the setup `merged` move). Rule for new work: when a step's successor is
   known, the runner rings it; a skill never carries "remember to tell X". Confidence: high [10][12][15].
4. **Close the User path to GitHub only.** Add `AskUserQuestion` to `permissions.deny` in every Role
   settings file (a bare deny removes it from context [3]); keep the `CF208` `PreToolUse` deny as a second
   net. In the `Stop` contract, a `last_assistant_message` that ends with a question to the User, and no
   Escalation recorded, is blocked with "ask the Agent that owns it, or open an Escalation". Confidence: high
   for the deny [3], medium for question detection (a heuristic on text; a prompt-hook judge is the
   fallback [1]).
5. **Watch from outside too.** The runner reads `claude agents --json` each loop: `waiting` with
   `waitingFor` set, or `idle` with an open ledger row, is a health problem at once [4]. This may also
   catch the #29881 stall [7] and API-error ends [1]; a stalled turn may read `busy`, so the ledger deadline
   is the net that surely catches it (our inference).
6. **Plan the Claude Code upgrade.** 2.1.319 adds `denyInsteadOfPrompting` [2][5], and 2.1.311 and 2.1.333
   fix `SubagentStop` and `asyncRewake` loops [2]. Treat it as a separate Story with the smoke test.

## Open questions

- Does the `Stop` hook on 2.1.308 behave as the 2.1.337 docs say (block, reason fed back, cap of 8)? A VM
  probe with one test session answers it.
- Does `--disallowedTools AskUserQuestion` or a bare `permissions.deny` remove the tool in an interactive
  tmux session on 2.1.308? Same VM probe.
- Does `claude agents --json` report `waitingFor: input needed` for an interactive tmux session with an
  open question? Same VM probe.
- No study measured stop hooks or mandatory handoffs against premature termination [17][29]. The next
  journey run, with the ledger counting each re-ring and each failure, is the Factory's own measurement.

## Source appendix

| [n] | Supports | Publisher | Pub date | Accessed | Confidence |
| --- | --- | --- | --- | --- | --- |
| [1] | Stop/SubagentStop contract, cap, fail-open, Notification, asyncRewake, PreToolUse deny and answer | [Anthropic — Claude Code hooks](https://code.claude.com/docs/en/hooks) | undated (2.1.337) | 2026-12-06 | high |
| [2] | Version of each fix and feature (2.1.85, 2.1.143, 2.1.311, 2.1.319, 2.1.333) | [Anthropic — Claude Code CHANGELOG](https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md) | 2026-12 | 2026-12-06 | high |
| [3] | A bare deny removes a tool from context | [Anthropic — permissions and CLI reference](https://code.claude.com/docs/en/permissions) | undated | 2026-12-06 | high |
| [4] | `claude agents --json`, `waitingFor`, plain-text question reads as waiting | [Anthropic — agent view](https://code.claude.com/docs/en/agent-view) | undated | 2026-12-06 | high |
| [5] | `denyInsteadOfPrompting`, `askUserQuestionTimeout` | [Anthropic — settings reference](https://code.claude.com/docs/en/settings-reference) | undated | 2026-12-06 | high |
| [6] | Agent teams: task status lags, teammates stop after errors | [Anthropic — agent teams](https://code.claude.com/docs/en/agent-teams) | undated | 2026-12-06 | high |
| [7] | Stop hook not fired on a mid-turn stall | [GitHub anthropics/claude-code #29881](https://github.com/anthropics/claude-code/issues/29881) | 2026 | 2026-12-06 | medium |
| [8] | Unsatisfiable stop gates loop hundreds of times | [GitHub anthropics/claude-code #103443, #113455, #113559](https://github.com/anthropics/claude-code/issues/103443) | 2026 | 2026-12-06 | medium |
| [9] | Typed input queued mid-turn dropped at turn end (tmux automation) | [GitHub anthropics/claude-code #85603](https://github.com/anthropics/claude-code/issues/85603) | 2026 | 2026-12-06 | medium |
| [10] | Workflows vs agents | [Anthropic — Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) | 2024-12-19 | 2026-12-06 | high |
| [11] | Errors compound; checkpoints and deterministic retries | [Anthropic — multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) | 2025-06-13 | 2026-12-06 | high |
| [12] | Orchestrating via code vs via LLM; handoffs | [OpenAI — Agents SDK multi-agent](https://openai.github.io/openai-agents-python/multi_agent/) | undated | 2026-12-06 | high |
| [13] | Run loop exit conditions; deterministic first | [OpenAI — A practical guide to building agents](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) | 2025-04-07 | 2026-12-06 | high |
| [14] | Structured-output router with conditional edges | [LangChain — workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents) | undated | 2026-12-06 | high |
| [15] | Workflow when steps are known or agents coordinate | [Microsoft — Agent Framework overview](https://learn.microsoft.com/en-us/agent-framework/overview/agent-framework-overview) | 2026-10-23 | 2026-12-06 | high |
| [16] | Deterministic exit on high-stakes paths | [Salesforce Engineering — Agent Graph](https://engineering.salesforce.com/?p=8509) | Jul 06 (year not shown) | 2026-12-06 | medium |
| [17] | MAST failure modes, frequencies, mitigation effects | [Cemri et al. — arXiv 2503.13657v3](https://arxiv.org/html/2503.13657v3) | 2025-10-26 | 2026-12-06 | high |
| [18] | Scheduler Agent Supervisor complete-by and retry cap | [Microsoft — Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/patterns/scheduler-agent-supervisor) | 2026-06-12 | 2026-12-06 | high |
| [19] | Pending-row deadline sweep with no timers | [AxonIQ — saga deadlines](https://docs.axoniq.io/saga-guide/5.3/deadlines/) | undated (5.x) | 2026-12-06 | high |
| [20] | Transactional outbox; forgotten publish | [microservices.io](https://microservices.io/patterns/data/transactional-outbox) | © 2026 | 2026-12-06 | high |
| [21] | Durable multi-agent; idempotent tool calls; escalation on timeout | [Temporal — durable, flexible multi-agent systems](https://temporal.io/blog/durable-flexible-multi-agent-systems) | 2026-08-06 | 2026-12-06 | high |
| [22] | Signal plus `wait_condition` timeout for HITL | [Temporal — HITL cookbook](https://docs.temporal.io/ai-cookbook/human-in-the-loop-python.md) | undated | 2026-12-06 | high |
| [23] | `waitForEvent` timeout strategies, escalate | [Inngest — human in the loop](https://www.inngest.com/docs/ai-patterns/human-in-the-loop) | undated | 2026-12-06 | high |
| [24] | `interrupt()` waits with no block; resume re-runs the node | [LangChain — interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | undated | 2026-12-06 | high |
| [25] | Serializable run state for approvals; idempotency | [OpenAI — Agents SDK human in the loop](https://openai.github.io/openai-agents-python/human_in_the_loop/) | undated | 2026-12-06 | high |
| [26] | Restart intensity and period | [Erlang/OTP — supervisor principles](https://www.erlang.org/doc/system/sup_princ.html) | undated | 2026-12-06 | high |
| [27] | Stuck detector patterns and thresholds | [OpenHands — agent stuck detector](https://docs.openhands.dev/sdk/guides/agent-stuck-detector) | undated | 2026-12-06 | high |
| [28] | Agent does not follow up with a colleague | [Xu et al. — TheAgentCompany, arXiv 2412.14161v3](https://arxiv.org/html/2412.14161v3) | 2025 | 2026-12-06 | high |
| [29] | Harness changes and early stopping | [arXiv 2609.20804 — harness design study](https://arxiv.org/html/2609.20804) | 2026-09-17 | 2026-12-06 | high |
| [30] | Over-clarification share by model | [Scale AI — LHAW, arXiv 2602.10525](https://arxiv.org/html/2602.10525v1) | 2026-02-11 | 2026-12-06 | high |
| [31] | Ask rates and late-clarification value | [Gulati et al. — arXiv 2605.07937](https://arxiv.org/html/2605.07937) | 2026-05-08 | 2026-12-06 | high |

## Staleness map

Computed with `recon_kit.py staleness`, windows in months: version 1, behavior 1, limitation 1, empirical 12,
pattern 24. Ledger tally: 9 claims, 8 verified, 1 unverified.

| Claim | Class | Pub | Re-check by | Stale now |
| --- | --- | --- | --- | --- |
| Stop-hook block continues the turn [1] | behavior | 2026-12 | 2027-01-01 | no |
| Stop-hook cap of 8, from 2.1.143 [2] | version | 2026-12 | 2027-01-01 | no |
| Stop hooks fail open [1] | behavior | 2026-12 | 2027-01-01 | no |
| #29881 silent stall unfixed [7] | limitation | 2026-05 | 2026-06-01 | yes — the issue was still closed as not planned on 2026-12-06; re-check on each Claude Code upgrade |
| A bare deny removes a tool [3] | behavior | 2026-12 | 2027-01-01 | no |
| `denyInsteadOfPrompting` needs 2.1.319 [2] | version | 2026-12 | 2027-01-01 | no |
| `claude agents --json` `waitingFor` [4] | behavior | 2026-12 | 2027-01-01 | no |
| MAST termination frequencies [17] | empirical | 2025-10 | 2026-10-01 | yes — the pattern conclusion does not rest on the exact numbers |
| Scheduler Agent Supervisor [18] | pattern | 2026-06 | 2028-06-01 | no |
| Deadline ledger sweep [19] | pattern | 2026-12 | 2028-12-01 | no |
| Vendors: code-owned workflow steps [15] | pattern | 2026-10 | 2028-10-01 | no |

Earliest re-check: the Claude Code claims, by 2027-01-01, or at the next Claude Code pin change, whichever
comes first.
