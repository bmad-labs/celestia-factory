# Run Your AI Software Factory Like a Real Engineering Org (Here's How)

- **Channel:** Cole Medin
- **URL:** https://www.youtube.com/watch?v=tNKmMhiOw9w
- **Duration:** 18:38
- **Evidence:** YouTube automatic English captions (`en-orig`) + 12 scene frames + 20 cue frames at diagram and demo moments
- **Full transcript:** [transcript.md](transcript.md)
- **Sponsor:** Port (whole video is a Port integration walkthrough)

## Thesis

A single AI software factory works on its own, but at enterprise scale (many repos, teams and factories) it needs a **wrapper**: guardrails, business context and observability around the factory. He wants to keep his own engineering loop unchanged and use a platform (Port) for that wrapper. Diagram "Port Around My Factory": "My factory is the agents — Port is the harness around them."

Advice: if you are starting out, keep it simple and stick to the core loop. Add the wrapper when you scale.

## Recap of the core loop (02:41–05:49)

Same factory as in "My AI Dark Factory Dream Is Dead":
- Plan the release with an agent (proof of concept or small epic, 10–20 tickets, PRD).
- Split into issues with dependency mapping.
- A cron job triggers laps: pick by priority and dependencies → plan → implement → validate as a user → separate code-review agent → merge only when CI is green and review passes.
- Merge to a staging branch, not production. Human tests the whole release, feeds problems back as new issues, ships when right.

## The four wrapper components

### 1. Agent and skill registry (06:25–09:06)

- Every agent and skill has an owner and is version-controlled centrally, then distributed to each factory.
- **Skills Registry** tracks copies and distinct versions across factories; drift is bad (screen: `agent-browser` 8 copies / 6 versions, `archon` 6 / 4, flagged "Copies have drifted: True").
- Every step of his loop is driven by a full skill, not a short prompt; that is why he trusts the factory.
- **Agent Registry** = roles in the factory. His six agents:

| Role | Platform | Model | Can touch |
|---|---|---|---|
| Planner (writes PRD, mission, holdouts with the owner) | claude-code | Claude Opus 5.5 | Port read-only via MCP; writes plan files only |
| Backlog splitter | local-codex | Codex gpt-6-astra | Opens issues only after owner approval |
| Builder (one claimed issue per lap) | local-codex | Codex gpt-6-astra | Branch + PR only, never main |
| App validator (black-box test against the issue) | local-codex | Codex gpt-6-astra | Runs the app in a sandbox lane; no repo writes |
| Reviewer | local-codex | Codex gpt-6-astra | Comments and approves; cannot merge its own |
| Merge gate | local-codex | Codex gpt-6-astra | Merges only when CI + app check + review pass |

- Lifecycle management for both: certify, publish, reject, deprecate skills; create, promote, update permissions, transfer ownership, decommission agents. Port's demo shows runtimes such as Claude Agents, GCP Vertex AI and AWS Bedrock.
- **Agent identity:** agents often borrow a human's GitHub credentials, so a broken commit cannot be attributed to engineer vs agent. Port assigns identities to agents.

### 2. Context lake (09:06–12:00) — his favorite part

- The loop is process only; it has no business context. The context lake pulls from GitHub, Jira, Slack, CI (and e.g. SharePoint): who owns it, what depends on it, where it runs.
- Example routing decision on a work item "Price checkout in the customer's local currency": **Human Required**, because blast radius is High and priority is High (service tier Internal, domain Marketing, owner listed).
- Used mainly during planning: his planning agent calls the Port MCP server for repo ownership, templates and readiness, then writes the PRD (found owner = Factory Team, repo at Bronze).

### Demo app (12:00)

"Team Knowledge Agent": a RAG app answering questions across repositories with source citations (2 repos, 193 files, 610 chunks indexed). Built in 2 days, hands-off after the PRD; 20 PRs in the release, all visible in Port.

### 3. Standards / scorecards (12:59–14:02)

Production Readiness scorecard = "is this repo ready for factory autonomy?" Hard rules, not prompts:
- **Bronze:** has owning team, README, .gitignore
- **Silver:** PR template, CODEOWNERS, CI workflow
- **Gold:** CI passing on main

Repos not at Gold get a checklist to fix before turning autonomy on. Every merged PR is graded against the standard.

### 4. Controls (14:02–16:49)

Port workflow "Scorecard to fix": scorecard rule result changes → owner approves the fix → file a GitHub issue.

Demo: he deliberately breaks CI → backend job fails → repo drops **Gold → Silver** → workflow waits for owner approval → approved → GitHub issue created → next factory lap fixes it → CI green → back to **Gold**. Self-repair with a fast human approval.

## Closing point (16:49)

He moved away from the dark factory (no planning, no staging, straight to production, could adjust its own CI and harness, no visibility). Port's approach matches his: owners built in, context for planning, approvals on standards; remove human checkpoints only where you choose.

## Key takeaways

1. Scaling factories needs ownership, shared context, standards and controls around the loop, not changes to the loop.
2. Centralize skills and agents with owners and versions; watch for drift across copies.
3. Give each agent role an explicit platform, model and permission boundary; give agents their own identity.
4. Feed business context (ownership, blast radius, service tier) into planning and routing decisions on when a human is required.
5. Define repo readiness as checkable rules; grade every merge against them.
6. Turn standard violations into approved issues the factory fixes itself.

## People and sources cited

- Port (platform; free up to 15 seats)
- Tools: Claude Code, Codex, GitHub Actions, Port MCP server
- His earlier video on the factory architecture (see "My AI Dark Factory Dream Is Dead")
