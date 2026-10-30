# Research Landscape: AI Software Factory (as of 2026-10-29)

Supporting research for the PRD. Scope: comparable systems, failure modes, agent-to-agent communication, Karpathy LLM wiki, self-improving harnesses with human approval, and factory metrics.

**Confidence legend:** **[P]** = read from the primary source in this session. **[S]** = secondary sources only. **[U]** = could not verify, or sources conflict.

---

## 0. Findings that would change the PRD

1. **Code is the weak fit for multi-agent work.** Anthropic, Cognition and Claude Code's own docs all say parallel *writers* on interdependent code fail. Cognition's 2026 follow-up says what works is "writes stay single-threaded, extra agents contribute intelligence" (read-only research, an independent reviewer, escalation to a stronger model, manager-child splits by isolated unit). **Requirement:** one writer per story and branch/worktree. Testers and reviewers stay read-only or own test files only. Labs never co-edit the same files. [P]
2. **The reviewer should not share the writer's context.** Devin Review works best when it reasons from the diff with no prior context. It needs a "communication bridge" so the coder can reject out-of-scope findings, which prevents review loops and scope creep. **Requirement:** the supervisor reviews against the blueprint and the diff from a fresh context, not from lab diaries. The lab gets a structured reply channel to accept or contest each finding. [P]
3. **"Lights-off" factories are the contested end of the spectrum.** Horthy (AI Engineer World's Fair 2026) argues that harness engineering cannot fix the problem, because RL training rewards passing tests and does not penalise eroding maintainability. Addy Osmani (Jul 2026) calls the result "comprehension debt". **Requirement:** the human gate must be explicit and set per loop (a human-merge step, or at least a human review of design and contracts), and maintainability must be measured, not assumed. [P]
4. **Review, not generation, is the bottleneck.** Faros telemetry (22k devs) reports more throughput alongside much worse review load, incidents and unreviewed merges. The exact percentages conflict between sources [U]. **Requirement:** the factory's output to the human must be batched decisions plus small, aligned PRs. "More PRs" is not a success metric. [P/U]
5. **Human escalation should be a structured, routable state, not chat.** BMAD's `bmad-build-auto` uses a terminal `blocked` status with `blocked_reason`, gives up after 5 review iterations that don't converge, and saves the attempted patch on an intent-gap halt. Archon's `wait` node creates one "attention item" (issue, recommendation, choices). HumanLayer's 12-Factor Agents (Factor 7): "contact humans with tool calls". **Requirement:** each escalation is a file or record with a non-technical question, a recommendation, options, a default, and a deadline, consumed by a batch inbox. [P]
6. **Relayed approvals are not consent.** Claude Code agent teams explicitly treat messages from other agents as untrusted, and an approval relayed by an agent is not user consent. **Requirement:** only a signed or explicit human decision record may approve escalations and administrator proposals. Leaders cannot forward "approval" downwards. [P]
7. **File-based channels are viable and already used.** Claude Code agent teams use per-agent JSON inbox files with file-locking on task claims. Anthropic's research system has subagents write outputs to storage and pass lightweight references, avoiding the "game of telephone". BMAD hands off state through plan files with status frontmatter. **Risk:** Claude Code reports "task status can lag" (agents forget to mark tasks complete). **Requirement:** channels need schema validation, atomic writes and locking, and liveness checks or nudges. Read state from artifacts, not chat output (BMAD guidance). [P]
8. **Shared markdown memory has a consistency problem.** The Karpathy LLM wiki pattern (Apr 2026) is single-maintainer by design. Multi-agent variants report that "the hard part is keeping it consistent when multiple agents and humans update it in parallel" [S]. **Requirement:** a single curator per wiki (the lab leader for a lab wiki, the administrator for the factory wiki), with promotion from private diaries to the wiki, an append-only `log.md`, and periodic lint. [P/S]
9. **Self-improvement should be advisory and human-gated.** LangSmith Engine opens PRs and separate prompt-change "proposal records". Nothing changes until an authorised user applies it, and nothing auto-merges [P]. Cursor Bugbot promotes learned rules from feedback signals and auto-disables rules that draw consistent negative feedback [S]. ACE (Agentic Context Engineering) warns about "context collapse" when an LLM repeatedly rewrites a playbook, and uses incremental delta updates instead [S]. **Requirement:** administrator outputs are diffs to the blueprint, instructions or skills, each with evidence links and an eval or replay check. Use delta edits, not wholesale rewrites, and support rollback.
10. **Token cost is high and must be budgeted.** Agents use about 4x chat tokens, and multi-agent systems about 15x (Anthropic). Agent-team cost scales linearly per teammate. StrongDM's provocation is "≥$1,000 tokens per engineer per day". **Requirement:** per-story token budgets, cost per merged PR as a first-class metric, and effort-scaling rules (Anthropic). [P]
11. **Platform constraint (if building on Claude Code agent teams):** experimental, no nested teams, one team per session, the lead is fixed, no resumption of in-process teammates, and teammates are not spawned in headless `-p` / Agent SDK mode. A 4-level hierarchy (lab → leader → supervisor → administrator) therefore needs its own orchestrator, using separate sessions and files, not native nesting. [P]

---

## 1. Comparable systems and positioning

| System | Positioning | Hierarchy | Human escalation | Self-improvement |
|---|---|---|---|---|
| **BMAD-METHOD `bmad-build-auto`** | One unattended run per ticket or intent: clarify, plan, implement, review, then terminal status. It does *not* choose the next ticket, loop the backlog or coordinate epics. An orchestrator (a human, an AI session, or the optional `bmad-loop`) owns dispatch. | Worker plus external orchestrator. Parallel epics need "a higher coordination layer". Each worker spawns its own review subagents (it halts `blocked` without subagent support). | `blocked` status with reason (unclear intent, failed verification, review not converging after **5 iterations**). Orchestrator-owned `plan_checkpoint` / `done_checkpoint` for human approval. The worker never sets `done`. Out-of-scope "deferred findings" are machine-readable output for the orchestrator. | Not built in; retrospectives are a separate skill. [P] |
| **Archon (coleam00)** | "Open-source harness builder for AI coding": YAML DAG workflows fix the phases and gates, and the AI provides judgment inside each node. Runs Claude Code, Codex and Pi. | `sdlc` pack: intake, build queue, specialist review "lenses", merge queue, and a "discoveries" workflow for out-of-task problems. Worktree per run. | `wait` node produces one attention item (issue, recommendation, choices) answered via web console, CLI, or chat adapters (Slack, Telegram and others). `loop` has `max_iterations`. Merge gate checks review verdict, CI, and whether the base branch is red. | None described. Claims 363 of 524 PRs merged 1–19 Oct 2026 were built by Archon runs (vendor claim). [P] |
| **Factory.ai Missions / Droids** | Multi-day orchestration for projects of roughly 1–500 features. | Orchestrator agent ("Mission Control") → milestones → fresh worker session per feature with clean context. Validation at milestone ends via user-facing QA. | Human co-plans and approves the plan, then monitors and can pause or redirect in plain language. Feature retry-limit warnings. Recommends "treat yourself as the project manager". Needs Agent Readiness Level ≥4 (scriptable app exercising), "or the mission cannot reliably verify its own work". | Readiness report and fix tooling for the repo, not for the agents. [P] |
| **OpenHands (Software Agent SDK)** | Open-source, model-agnostic agent SDK (MLSys 2026 paper). Sandboxing, deterministic replay, REST/WebSocket server. | Sub-agent delegation primitives. | Not verified. | Not verified. [S/U] |
| **Devin (Cognition)** | Autonomous cloud engineer. | "Devin can manage Devins": a coordinator scopes the work, spawns managed Devins in isolated VMs, monitors them, resolves conflicts and compiles results (about Feb 2026). Devin Review acts as a separate verifier. "Smart Friend" escalates to a stronger model. | Each child session can be opened and messaged by a human. Formal escalation to humans was not found [U]. | Playbooks generated or refined from successful sessions. Knowledge-entry deduplication. [S] |
| **GitHub Copilot coding agent / Agent HQ** | Assign an issue → background agent → draft PR → requests your review. Agent HQ (Universe, Oct 2025) adds "Mission Control" to assign, steer and track agents from multiple vendors. | One branch and one PR per task. Custom agents, skills, hooks and MCP. | Human PR review is the gate. Branch protection and rulesets apply. Copilot sees the issue only as it stood at assignment, and later instructions go as PR comments. Actions-based sessions are capped at 59 minutes. | None. [P for docs, S for Agent HQ] |
| **Claude Code subagents / agent teams** | Subagents return results to the caller. Agent teams (experimental) add a lead, teammates, a shared task list with dependencies, and a mailbox. | One level only: no nested teams, fixed lead. Docs say "start with 3–5 teammates" and "5–6 tasks per teammate". | Permission prompts bubble to the lead. Hooks act as quality gates (`TeammateIdle`, `TaskCreated`, `TaskCompleted`, where exit code 2 blocks with feedback). Plan-approval requests go to the lead. | None native (CLAUDE.md and memory are manual). [P] |
| **OpenAI Codex** | Parallel cloud tasks in isolated containers. AGENTS.md for repo conventions. Automated PR review. | 2026 "agents view" and Codex Cloud details come from one blog [U]. | PR review. | Not found. [S/U] |
| **MetaGPT / ChatDev** | Research frameworks that model a software company with roles. MetaGPT encodes SOPs: agents exchange **structured documents** via a **publish-subscribe shared message pool** rather than dialogue. ChatDev uses chat chains with "communicative dehallucination" (ask for specifics before answering). | Fixed role pipeline (PM → architect → engineer → QA). | None (fully automated). | Both were studied in the MAST failure taxonomy (below). [S] |
| **HumanLayer** | Started as a human-approval SDK (agent pauses and asks a human over Slack or email). Now CodeLayer (an IDE for parallel Claude Code sessions) plus the 12-Factor Agents and ACE-FCA guides. Dex Horthy is the leading critic of lights-off factories. | Research → Plan → Implement with "frequent intentional compaction" to markdown, keeping context under about 40%. | Factor 7: "contact humans with tool calls", async. | n/a [S] |
| **StrongDM software factory** | The most extreme public "dark factory": "Code must not be written by humans… must not be reviewed by humans." | Specs and scenarios drive agents. | None by design. Validation replaces review. | Scenarios are kept outside the repo as a **holdout set**. "Satisfaction" is the probabilistic fraction of trajectories that likely satisfy the user. A Digital Twin Universe clones Okta, Slack, Jira and others for testing. Benchmark: ≥$1,000 tokens per engineer per day. [P] |
| **Gas Town / Gas City (Steve Yegge, Jan / Apr 2026)** | A hierarchy of Claude Code agents with named roles (Mayor, Polecats, Witness, Refinery, Deacon). All work and messaging flows through "Beads", a git-versioned JSON work ledger in `.beads/`. Closest analogue to the proposed factory's role hierarchy. Reception is polarised: one critique is "add one more layer of agent and surely this time it will work". | | | [S/U] |

Sources:
- BMAD autonomous loops: https://docs.bmad-method.org/build/autonomous-development-loops/ · https://docs.bmad-method.org/reference/build-auto/
- Archon: https://github.com/coleam00/archon
- Factory Missions: https://docs.factory.com/missions/overview · https://factory.ai/news/missions
- OpenHands SDK: https://proceedings.mlsys.org/paper_files/paper/2026/hash/8ae9cf363ea625161f885b798c1f1f78-Abstract-Conference.html · https://www.emergentmind.com/topics/openhands-agent-framework
- Devin: https://cognition.ai/blog/devin-can-now-manage-devins · https://docs.devin.ai/enterprise/features/advanced-mode
- Copilot: https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent · https://docs.github.com/en/copilot/using-github-copilot/coding-agent/using-copilot-to-work-on-an-issue · https://github.blog/news-insights/company-news/welcome-home-agents/
- Claude Code agent teams: https://code.claude.com/docs/en/agent-teams
- Codex: https://codex.danielvaughan.com/2026/10/08/openai-devday-2026-recap-codex-cloud-agents-view-gpt61-sol-code-review-security-cloud/ [U]
- MetaGPT / ChatDev: https://arxiv.org/abs/2308.00352 · https://arxiv.org/html/2307.07924v5
- HumanLayer: https://www.humanlayer.com/ · https://github.com/humanlayer/12-factor-agents · https://github.com/humanlayer/advanced-context-engineering-for-coding-agents
- StrongDM: https://factory.strongdm.ai/
- Gas Town: https://dark-factory-kb.pages.dev/steve-yegge-gas-city.html · https://dark-factory-kb.pages.dev/steve-yegge-beads.html

---

## 2. Known failure modes of multi-agent coding systems

### Dex Horthy: "Harness Engineering is not Enough: Why Software Factories Fail" (AIE World's Fair 2026) [P]

- **Root cause is the models, not the harness.** RL rewards binary test-pass. In Horthy's words, "If the tests pass, we win, but there is no penalty for eroding codebase maintainability." Symptoms include needless try/catch blocks and expedient type casts.
- **The bottleneck moves to review and testing.** Implementation takes minutes, while review takes hours or days.
- **Maintainability decays unseen.** HumanLayer's own July 2025 lights-off trial: when agents got stuck, humans had to investigate code nobody had read. Horthy's anecdotal estimate is that degradation shows after 3–6 months in fast-moving repos.
- **Recommendations:**
  - Restore code review for now.
  - Review the product first, then the architecture (contracts, data models), then the program design (types, signatures, call stacks).
  - Plan in vertical slices.
  - Keep PRs small and aligned.
  - Spend about 30 minutes of planning to save hours of review (anecdotal).
- Cites the Faros AI telemetry. The talk itself says these are "reported warning signs, not proof".
- https://ai.engineer/talks/harness-engineering-is-not-enough-why-software-factories-fail · https://www.youtube.com/watch?v=Ib5GBkD555M

### Cognition: "Don't Build Multi-Agents" (Jun 2025) → "Multi-Agents: What's Actually Working" (Apr 2026)

- **2025** [S]: share full context and traces, not isolated messages. "Actions carry implicit decisions", so parallel agents make incompatible choices. The Flappy Bird example has one agent build the background and another the bird, and their styles clash. Default to a single-threaded agent with compression of long histories.
- **2026** [P]: still true for parallel-writer swarms. What works:
  - read-only subagents;
  - a generator-verifier review loop (about 2 bugs per PR, ~58% severe);
  - a "Smart Friend" stronger model, which only works if the primary is also strong. Weak primaries don't know when to escalate or what to ask;
  - manager-child map-reduce.
- **Manager-child pitfalls:** managers become over-prescriptive, agents wrongly assume shared state, and children don't report back by default.
- **Open problems:** how a child surfaces discoveries that should change its siblings' work, and how to transfer context without overwhelming the receiver.
- https://cognition.com/blog/multi-agents-working · https://jxnl.co/writing/2025/09/11/why-cognition-does-not-use-multi-agent-systems/

### Anthropic: "How we built our multi-agent research system" (Jun 2025) [P]

- Multi-agent beat single-agent by 90.2% on research. Token usage explains about 80% of variance. Agents use about 4x chat tokens, and multi-agent about 15x.
- Coding is a poor fit: fewer parallelisable subtasks and heavy shared context.
- Vague delegation produced duplicated work and gaps. Each handoff needs an objective, output format, tool guidance and boundaries.
- Errors compound in stateful agents, so resume from checkpoints. Synchronous lead-waits-for-batch is a bottleneck, and async adds state-consistency and error-propagation problems.
- Subagents write to external storage and return references, which avoids the "game of telephone".
- https://www.anthropic.com/engineering/multi-agent-research-system

### MAST: "Why Do Multi-Agent LLM Systems Fail?" (Berkeley, 1600+ traces, 7 frameworks including ChatDev and MetaGPT) [S]

- 14 failure modes in 3 groups:
  - **System design / specification:** disobeying task or role specs, repeating steps, losing conversation history, not recognising termination.
  - **Inter-agent misalignment:** withheld information, ignored input, derailment.
  - **Task verification:** a reviewer checks that code compiles but not that it meets the request, or terminates too early.
- Design issues are the largest share (about 44% per one summary [U]).
- https://arxiv.org/abs/2503.13657

### Other evidence

- **Faros AI "Acceleration Whiplash" (2026, 22k devs, 4k teams)** [U]:
  - Throughput is up (epics per dev +66%, PR merge rate +16%).
  - Incidents per PR are up (+242.7% headline), review time is up (+441.5%), 31.3% of PRs are merged with no review, and bugs per dev are up 54%.
  - Faros's own FAQ uses different figures (about 3x incidents per PR, about 5x review time), and the study is correlational.
  - https://www.faros.ai/research/ai-acceleration-whiplash · https://faros.ai/blog/ai-acceleration-whiplash-takeaways
- **Addy Osmani, "Software Factories, Light and Dark" (Jul 2026)** [P]:
  - Failure modes: comprehension debt, a surplus of bad PRs, context drift in long loops, a review-gate bottleneck, and running every loop in one uniform mode.
  - Advice: "only as much autonomy as you can cheaply verify", state-machine workflows with free reasoning inside steps, and keeping humans on auth, billing and public API contracts.
  - Rule of thumb: agents hold the thread for about 3–10 steps and lose it past about 20 (anecdotal).
  - https://addyosmani.com/blog/software-factories/
- **PostHog "Can software factories actually work?" (Aug 2026)** [P]:
  - At PostHog, agents write about 70% of PRs, and humans still skim at least 80% of them.
  - Critique: splitting "decide what to build" (human spec) from "build it" means the agent starts with no product context.
  - Fix: feed production signals (usage, logs, feedback) to agents.
  - https://posthog.com/newsletter/software-factories
- **Context rot (Chroma, Jul 2025)** [S]: all 18 tested frontier models degrade as input length grows, even on trivial tasks. This argues for short, fresh contexts per role. https://research.trychroma.com/context-rot
- **Human focus / "AI brain fry"** [S/U]:
  - BCG (Apr 2026) describes cognitive overload from managing many agents.
  - Simon Willison reportedly says running 4 parallel agents leaves him drained by 11am.
  - Practitioner estimate: throughput plateaus around 8 agents.
  - METR 2025: experienced developers were 19% slower with AI but felt 20% faster.
  - https://builtin.com/articles/ai-brain-fry-software-developers · https://alexriosme.substack.com/p/running-five-agents-in-parallel-is

**Summary of what breaks:**

- **Context loss across handoffs:** the receiving agent lacks implicit decisions.
- **Telephone-game summarisation:** detail is lost at each hop.
- **Conflicting implicit choices** between parallel writers.
- **Managers over-prescribing, children not reporting back.**
- **Weak verifiers:** compile or tests-pass treated as done, and tests can be gamed.
- **Unclear termination and runaway loops.**
- **Token cost:** about 15x.
- **Drift and context rot** in long sessions.
- **Maintainability and comprehension debt.**
- **Review bottleneck:** this simply moves to the human.

---

## 3. Agent-to-agent communication patterns that work

- **Structured artifacts over dialogue.** MetaGPT's SOPs use structured documents in a pub-sub message pool, which avoids pairwise O(n²) chatter [S]. BMAD passes state through plan files with status frontmatter and machine-readable result sections. The orchestrator reads `status` from artifacts, "not from chat output" [P].
- **Shared filesystem as memory / blackboard.**
  - Manus: "the file system as the ultimate context", with restorable compression that drops content but keeps the path [P]. Recitation of `todo.md` fights goal drift. Secondary sources report Manus later found about a third of actions went to updating todo.md and moved to a planner agent [S/U].
  - Anthropic long-running harness: an initializer agent writes `init.sh`, `claude-progress.txt` and a feature list, and each new session reads the progress file and git log ("engineers working in shifts") [S].
  - https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus · https://anthropic.com/engineering/effective-harnesses-for-long-running-agents
- **File-based mailboxes (evidence that it works in production):** Claude Code agent teams store each agent's mailbox as a JSON file (`~/.claude/teams/{team}/inboxes/{agent}.json`). Entries are schema-validated on read, and invalid ones are removed and reported. A send counts only if the file write succeeds. Task claiming uses **file locking**. Known issue: task status lags when agents forget to update it [P]. Gas Town uses a git-versioned JSON ledger ("Beads") as the single coordination medium [S].
- **Pass references, not payloads.** Subagents store outputs externally and return pointers (Anthropic) [P].
- **Structured handoff contents** (Anthropic delegation lesson): objective, output format, tools and sources, boundaries, and effort budget [P]. Cognition: share a fork of the full context when escalating, "ask broad questions", and let the stronger agent push back [P].
- **Escalation protocols:**
  - BMAD: `blocked` plus reason, an iteration cap, and a patch saved on halt.
  - Archon: an attention item with a recommendation and choices.
  - HumanLayer: a human-contact tool call delivered asynchronously over Slack or email.
  - Factory: pause the orchestrator and give a plain-language redirect.
  - Cognition: mandatory check-ins or domain rules (e.g. "always escalate merge conflicts").
  - [P/S]
- **A2A protocol:** open standard (originally Google, now Linux Foundation, joining the Agentic AI Foundation; TSC includes AWS, Microsoft, Google, IBM, Salesforce, SAP, ServiceNow). It covers *agent-to-agent between opaque services*, while MCP covers agent-to-tool. Concepts are Agent Cards (JSON discovery) and a Task lifecycle that includes an `input-required` state. The status of v1.0 (reported 2026) and the card path are not verified [U]. **Fit:** overkill for a single-repo local factory, but its task states (`submitted → working → input-required → completed / failed / canceled / rejected`) are a good vocabulary for channel message status. https://a2a-protocol.org/latest/

**Implications for one-markdown-file-per-channel:**

- **Format.** Use append-only entries with a fixed header (id, from, to, type, status, refs, timestamp), so files are greppable like Karpathy's `log.md` prefixes.
- **Concurrency.** Use a lock or atomic append for concurrent writers.
- **Ownership.** Give each channel an owner who summarises or rotates it, because long channel files become context rot.
- **Routing.** A machine-readable status lets leaders and supervisors route without reading prose.
- **Payloads.** Put references to artifacts (PR, spec, diary entry) in the channel instead of pasted content.

---

## 4. Karpathy "LLM wiki" pattern

**What it is** [P] (gist created 2026-04-04: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f):

- **The idea.** Instead of RAG re-deriving answers from raw documents on every query, an LLM incrementally **compiles** sources into a persistent, interlinked markdown wiki: "a persistent, compounding artifact". Obsidian is the viewer, the LLM is the programmer, and the wiki is the codebase. It is a git repo of markdown.
- **Three layers:**
  - **Raw sources:** immutable, read-only to the LLM.
  - **The wiki:** LLM-owned summaries, entity, concept and comparison pages ("You read it; the LLM writes it").
  - **The schema:** CLAUDE.md or AGENTS.md defining structure, conventions and workflows, co-evolved with the human.
- **Special files:**
  - `index.md`: a content catalog with one-line summaries, read first on every query. It works without embeddings up to about 100 sources and hundreds of pages.
  - `log.md`: append-only, with greppable prefixes such as `## [2026-04-02] ingest | Title`.
- **Operations:**
  - **Ingest:** one source can touch 10–15 pages. Karpathy prefers one source at a time under supervision.
  - **Query:** answers carry citations, and good answers are filed back into the wiki.
  - **Lint:** contradictions, stale claims, orphans, missing cross-references.
- **Rationale.** Maintenance is why human wikis die, and LLMs don't get bored.
- **Status.** The gist is deliberately abstract, a pattern to instantiate per domain.

**How people use it for agent shared memory** [S]:

- **WUPHF:** a private per-agent notebook (`agents/{slug}/notebook/*.md`) plus a shared team wiki with a **promotion flow**, all markdown and git, with no vector DB. This maps directly onto *diary → lab wiki → factory wiki*.
- **DEV write-up:** three agents that never message each other and use a shared wiki as their only memory channel.
- **Agentic AI Foundation post (Jun 2026):** treats the LLM wiki as agent memory with AGENTS.md as the schema.
- **Ecosystem:** about 200+ implementations [U].
- **Open problem:** concurrent multi-writer consistency.
- Links: https://aaif.io/blog/karpathys-llm-wiki-as-agent-memory · https://dev.to/abuzar_gore_54993f7231f55/llm-wiki-multi-agent-memory-without-rag-9dl · https://skeptiklog.pages.dev/posts/reddit/2026-04-23-wuphf-karpathy-llm-wiki/ · https://kfchou.github.io/llm-wiki-google-okf/

**Fit notes:**

- Diaries are the raw, immutable layer.
- Wikis are the curated layer with a single maintainer.
- The schema file per wiki is human-approved.
- Lint is a natural job for the administrator.
- "File good answers back" corresponds to promoting a confirmed fix or lesson into the wiki.

---

## 5. Self-improving harness patterns with human approval

- **LangSmith Engine (LangChain, 2026)** [P]:
  - Reads production traces, then detects and ranks issues.
  - Opens PRs or MRs with code fixes in a sandbox.
  - Writes **prompt changes to a separate proposal record**, and "no prompt changes until an authorized user applies them".
  - Recommends eval dataset examples.
  - "Outputs are advisory": no auto-merge or auto-deploy. Opt-in and admin-enabled.
  - Learning from confirmed fixes is not described [U].
  - https://docs.langchain.com/langsmith/engine-security.md · https://docs.langchain.com/langsmith/engine.md
- **Cursor Bugbot learned rules (2025–26)** [S]:
  - Learns from three signals: emoji reactions, developer replies, and human-reviewer comments on issues it missed. These become candidate rules.
  - Rules are promoted on positive signal and **auto-disabled on consistent negative feedback**, and users can edit them.
  - Vendor-reported resolution rate rose from 52% to about 80%.
  - https://cursor.com/blog/bugbot-learning
- **Devin playbooks** [S]: turns successful sessions into reusable playbooks, refines them from feedback, and deduplicates knowledge.
- **ACE: Agentic Context Engineering (arXiv 2510.04618, Oct 2025)** [S]:
  - A Generator, Reflector and Curator evolve a "playbook" via **incremental delta updates** plus a periodic grow-and-refine dedupe.
  - Named failure modes of naive self-editing: **brevity bias** and **context collapse** (repeated LLM rewriting shrinks and loses detail).
  - Feedback comes from execution signals rather than labels.
  - https://arxiv.org/abs/2510.04618
- **StrongDM holdout scenarios** [P]: keep evaluation scenarios outside the repo so agents can't overfit or game them. This is the right shape for validating administrator-proposed changes.
- **Claude Code hooks** [P]: deterministic gates (`TaskCompleted` exit code 2) are a place to encode lessons as checks rather than prose.

**Pattern for the administrator role:**

1. Evidence: diaries, metrics, channel logs, and interviews.
2. A hypothesis.
3. A delta diff to the blueprint, instructions or skills, with citations.
4. Offline check: replay on held-out scenarios or past stories.
5. Human approve or reject, recorded.
6. Rollout behind version.
7. A metric watch, with rules auto-flagged or auto-disabled on regression.

Never self-apply. Prefer adding checks or hooks over adding prose.

---

## 6. Metrics for an agent factory

Used or proposed in the sources:

| Metric | Source / note |
|---|---|
| **PR acceptance (merge) rate**, stratified by task type | Academic studies of agent PRs. Task type dominates: chore 84% vs perf 55% acceptance. 83.8% of agent PRs merged and 54.9% merged without modification (2025 study). The top rejection cause is reviewer abandonment. https://arxiv.org/html/2602.02345 · https://arxiv.org/pdf/2601.15195 · https://arxiv.org/pdf/2509.14745v1 [S] |
| **Merged without modification %** | As above. A proxy for alignment with the blueprint. |
| **Review cycles per PR / non-convergence rate** | BMAD caps at 5 and Archon at `max_iterations`. Track the distribution, not just the cap. [P] |
| **Bugs caught by reviewer per PR, severity mix** | Devin Review: about 2 per PR, about 58% severe. [P] |
| **Reviewer-finding resolution rate** | Bugbot: 52% → about 80% (vendor). [S] |
| **Escalation (blocked) rate and reason mix; human decision latency** | BMAD `blocked_reason` taxonomy. Archon attention items. [P] |
| **Held-out scenario pass rate / "satisfaction"** | StrongDM: probabilistic share of trajectories that satisfy the user. [P] |
| **Tokens / $ per merged PR (or per story)** | No published standard found [U]. Anthropic: tokens explain 80% of variance. StrongDM: $1k per engineer per day. Agent teams scale linearly. |
| **Downstream quality:** incidents per PR, bugs per dev, churn/rework, unreviewed-merge %, review time | Faros "Acceleration Whiplash". [U on exact numbers] |
| **Maintainability proxies** | Horthy concedes there is no good benchmark. Candidates: change-coupling or "shotgun surgery" smell rates, churn on recently-agent-touched files, and the FrontierCode-style quality judge (https://cognition.com/blog/frontier-code). PostHog: 63% of changed lines are in existing files and 40% of commits are fixes. [P/S] |
| **Human comprehension / attention** | Osmani: "how much of the system any human still understands" beats token utilisation. Candidate measures: human interrupts per day, batched decisions per batch, and time-to-decision. [P, operationalisation is ours] |
| **Agent readiness level of repo** | Factory: Level ≥4 is required for reliable self-verification. [P] |

**Suggested core set for the PRD** (our synthesis):

- First-pass supervisor approval %
- Mean review cycles, and % hitting the 3-cycle cap
- Escalations per merged PR, and human decision latency
- Human-merge acceptance %, and % merged without human edits
- Cost (tokens and $) per merged PR
- Held-out scenario pass rate for blueprint acceptance criteria
- Post-merge defect or revert rate within N days
- Administrator proposal acceptance rate, plus metric delta after rollout
