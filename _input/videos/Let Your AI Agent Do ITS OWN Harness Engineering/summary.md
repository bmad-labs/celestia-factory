# Let Your AI Agent Do ITS OWN Harness Engineering (Here's How)

- **Channel:** Cole Medin
- **URL:** https://www.youtube.com/watch?v=TVhhmhvCovg
- **Duration:** 16:19
- **Evidence:** YouTube automatic English captions (`en-orig`) + 13 scene frames + 20 cue frames at demo moments
- **Full transcript:** [transcript.md](transcript.md)
- **Sponsor:** LangChain (whole video is built on LangChain's Managed Deep Agents and LangSmith)

## Thesis

Harness engineering, the practice of improving the rules, skills and workflows around a coding agent by learning from its mistakes, applies directly to production agents. Modern production agents are built like coding agents: mostly markdown (instructions, skills, memories). So the agent can propose its own harness improvements from real failures, while a human approves every change.

## Coding-agent harness maps one-to-one to production agents (01:05)

Diagram "The Primitives of Agentic Coding": Agent = Model + Harness ("In 2026 the harness matters more than the model"). Five primitives in composition order:

| Coding agent primitive | Production agent equivalent |
|---|---|
| Rules (standing context) | System prompt / `instructions.md` |
| Subagents (delegated jobs) | Multi-agent workflows |
| MCP / tools (reach outside) | Connections / tools |
| Skills (banked processes) | Workflows, replacing many coded tools |
| Hooks (guarantees) | Guardrails on tool calls and conversation start/end |

## Building the agent (03:57)

- `agent.py` is about 30 lines: `define_deep_agent(name="member-help-desk", model=GLM, tools=[...], subagents=[log_reader], middleware=[SharedMemoryGuard()])`. A `log_reader` subagent on a cheap open model digests long pasted logs first.
- `instructions.md` at the agent root is picked up automatically (like `CLAUDE.md` / `AGENTS.md`); skills live in `skills/`. The platform bundles everything for local runs and deployment.
- Model in the demo: GLM 5.3 Flash ("a cheap open model").

## Diagram: "Let your agent do its own harness engineering"

Member → ticket → Help desk agent (Managed Deep Agents) → answers. Context Hub (the harness) holds `memories/agent/AGENTS.md` (shared lessons), `instructions.md`, `skills/`; the agent reads it on every run. Rule: "only learns from fixes a person confirmed."

### Loop 1: memory (05:10–11:45)

1. Agent answers but **surfaces uncertainty** instead of guessing; still tries to help.
2. Uncertain case is escalated to a **team inbox**.
3. A human confirms or corrects the fix.
4. Agent writes a **lesson**: a solved case in shared memory (`AGENTS.md`, no member names) plus private per-user memory.
5. Lessons are retrieved selectively, not dumped into context. Escalations drop as the agent learns.

**Live demo** (Dynamis member help desk, questions based on real support requests about Archon):
- Nina: committed a fix to `plan.md` locally, but `archon workflow run` used the old text. Agent says "I don't have enough yet to say for sure", asks for three pieces of evidence, escalates (inbox 4 → 5).
- Cole confirms: Archon builds the run worktree from `origin/main`, so `git push` then rerun. Agent updates shared `AGENTS.md` and Nina's private memory in about 10 seconds.
- Omar: PR from an Archon run is missing three commits made this morning. A different symptom, same cause. Agent answers confidently ("Likely not a bug"), citing the 2026-10-18 lesson, with a check command `git log origin/main..HEAD`.
- Per-user memories are isolated by guardrails; a check confirms "No member names in shared memory."

### Loop 2: LangSmith Engine (11:45–14:30)

- LangSmith traces every production run. The Engine groups failures into issues (e.g. "Delete tool crashes member runs", "Final-reply LLM call hangs", "Member memory resets", "Agent writes invented dates", "Member's name written into shared memory").
- Each issue shows the description, the trace evidence, and a **proposed fix** as a small diff to `instructions.md` (example: shared memory is append-only; never delete a file under `/memories/agent/`).
- Human clicks **Apply**. He does not let the agent change itself without approval: autonomous self-modification means losing control of where the agent is heading.
- Harness changes are versioned like commits; versions can be promoted to Staging/Prod or rolled back.
- Same agent deployed to Slack.

## Result (14:45)

Scoreboard of 14 held-out tickets, never seen during learning, graded by code (the answer must contain the actual fix):
- Day one, empty shared memory: **4/14** (Archon 0/8, controls 2/2)
- After one round of learning from team-confirmed fixes plus applied Engine suggestions: **13/14** (Archon 8/8, controls 1/2)

## Key takeaways

1. Treat a production agent's harness like a coding agent's: markdown rules, skills, subagents, tools, hooks.
2. Make the agent surface uncertainty and escalate instead of guessing.
3. Store confirmed fixes as retrievable lessons, shared (anonymized) and per-user (isolated).
4. Mine production traces for failure patterns; let the system propose concise harness diffs.
5. Keep a human approval step for every harness change; version and allow rollback.
6. Evaluate on held-out cases scored by code, not by eye.
7. Harness engineering is ongoing, not a one-time job.

## People and sources cited

- LangChain: Managed Deep Agents, LangSmith, LangSmith Engine, Context Hub
- Archon (his workflow tool), Dynamis community
- LangSmith promo: $50 credits with code "COLEM" (caption spelling "Cole M")
