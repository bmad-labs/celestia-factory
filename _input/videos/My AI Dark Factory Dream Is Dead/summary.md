# My AI Dark Factory Dream Is Dead (Here's What Actually Works)

- **Channel:** Cole Medin
- **URL:** https://www.youtube.com/watch?v=GQatuTWSRqY
- **Duration:** 19:16
- **Evidence:** YouTube automatic English captions (`en-orig`) + 12 scene frames + 19 cue frames at diagram moments
- **Full transcript:** [transcript.md](transcript.md)
- **Sponsor:** Port (07:30–08:55)

## Thesis

A "dark factory" (Level 5 autonomy: give a high-level document, get shipped code in production, no human involved) cannot work, even with much better models. The bottleneck is not build quality but **intent**: models get better at writing code, not at reading what we actually want, and agents do not keep a codebase maintainable on their own. What works is an **AI software factory**: the same autonomous build loop, but scoped to one release at a time, with humans in the loop at planning, at staging, and when the system escalates.

## Dark factory vs software factory

| | Dark factory | Software factory |
|---|---|---|
| Input | One high-level document for the whole app | One release: a proof of concept (greenfield) or a small epic (brownfield) |
| Intent | Agent fills gaps in intent | Human plans scope and out-of-scope with an agent |
| Human role | None ("nobody is in the chair") | Plans release, optionally approves the split and PRs, tests in staging, handles escalations |
| Output | Straight to main/production | Merges to a staging branch; human tests the whole release before production |

Diagram at 00:00 "THE AI DARK FACTORY": PRD → Plan → Build → Judge → Merge → on main. "Every gate in here is a script or an agent."

## Why the dark factory fails (01:37–05:00)

- Inspiration was Dan Shapiro's blog post "The Five Levels: From Spicy Autocomplete to the Dark Factory" (Jan 23 2026). Level 5 = "the engineer manages the goals and the system, not the code."
- Problem 1, intent: humans never communicate features and maintenance preferences perfectly; models cannot read minds. He rejects the argument that models will eventually have better intent than us; we know our customers best.
- Problem 2, maintainability: agents sprawl. Cites Dex Horthy (HumanLayer), AI Engineer World's Fair talk "Harness Engineering is not Enough: Why Software Factories Fail". Horthy also started with a dark factory and added human review back.

## The factory, in three parts (diagram "How My AI Software Factory Runs")

### Part 1: Plan the release, then split it (08:55–13:15)

- **Planning is deliberately outside the factory.** Use your own planning process (PRD, architecture doc). Human fully in the loop.
- **Scope rule of thumb:** an epic that splits into 10–20 tickets.
- **Write two things before any code:**
  - *The next release*: what it does, and what it must never become (explicit out-of-scope list).
  - *Holdout scenarios*: how we will know it works. Kept outside the builder's context so it cannot overfit the implementation to the tests ("agents are sycophantic"). App validation runs them in Part 2.
- **Split:** the factory slices the release into GitHub issues and maps dependencies with labels (example on screen: #29, #31, #32, #34 start in parallel; #30 waits for #29). Each issue has a problem statement, checkable acceptance criteria and a "depends on" field.
- **Human-in-the-loop toggles:** approve the split or not, review PRs before merge or not. Strict for compliance work; loose for a bug backlog.

### Part 2: The loop (13:15–17:45)

"One issue per lap, and we can run many laps at once." Issue is the input, pull request is the output.

| Step | What it does | Hard rule shown on diagram |
|---|---|---|
| Pick | Chooses ONE issue, applies a claim label so parallel laps skip it | 3 tries, then ask me |
| Route | Simple → "Ship Simple" (small changes, fixes to open PRs); complex → "Ship" (full pipeline) | — |
| App validation | Uses the app like a user (click buttons, type into inputs); runs the holdout scenarios | — |
| Code review | Separate agent; simplicity, maintainability, correctness | 2 send-backs max; protected files off limits |
| Merge | Reviewer merges into the staging branch | CI green; only the reviewed code |

- Failures in validation or review go back "with evidence, fixed on a later lap" through the simple workflow.
- **Manager agent** (newest addition): runs every 2–3 hours, looks across all laps, realigns issues when dependencies change, finishes stuck workflows, and alerts the human when needed. He handles alerts with his main Claude Code "second brain" agent.
- **Protected context:** `mission.md` / `engineering.md` (out-of-scope items, high-level direction) plus global rules. The factory must never edit these, so it cannot change its own permissions or behavior.
- **Per-node model choice for token efficiency:** strongest models (Opus 5.5, GPT-6 Astra) for planning; cheaper models (e.g. Sonnet 5.5) for picking and simple builds. Runs hundreds of laps per week without hitting rate limits.

### Part 3: Test it, feed it back (17:45–18:45)

- Merged PRs land in **staging**; the human tests the whole release "like a customer".
- Anything off becomes a **new issue**, which the factory picks up automatically. Example round on screen: "Search misses capital letters → #44", "Import button is hard to find → #45", "Dark mode text is too faint → #46".
- "Why staging first": every PR already passed two reviewers; no plan captures all intent; using the whole release shows the gaps.
- When right, ship to production, then start the next release.

## Sponsor segment: Port (07:30)

Port maps services, owners, docs and standards into a "context lake". Shown: Claude Code querying Port via MCP for ownership and Production Readiness checks (service at Bronze, failing 3 of 11 checks), and PR metrics (101 PRs merged in 30 days, median 31 min from open to merge). Free up to 15 seats.

## Key takeaways

1. Full autonomy fails on intent and maintainability, not on model capability.
2. Keep the autonomous loop, but scope input to one release and keep humans at planning and staging.
3. Holdout scenarios hidden from the builder reduce overfitting to tests.
4. Route issues by complexity; cap retries and send-backs; protect core rule files from the agent.
5. A periodic manager agent adds cross-lap coordination and escalation.
6. Batch human review: test the whole release in staging, feed fixes back as new issues.
7. Match model strength to each node to control token cost.

## People and sources cited

- Dan Shapiro — "The Five Levels: From Spicy Autocomplete to the Dark Factory"
- Dex Horthy (HumanLayer) — "Harness Engineering is not Enough: Why Software Factories Fail" (AI Engineer World's Fair)
- Tools: Claude Code, Codex, GitHub issues/labels, Port
- "Jev" (used to pick and route tasks, 13:50) is the automatic caption's spelling; actual name unverified
