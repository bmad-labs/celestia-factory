# AI Software Factory — Business Intent

Source: 3 main sources (IDEA, CHAT, BMAD-DOCS) and 6 background sources (V-FOCUS, V-HARNESS, V-DARK, V-ORG, V-SKILL, RESEARCH). See [memlog.md](memlog.md). Decisions: [memlog.md](memlog.md) C1–C15.

Scope: business need, features, requirements, acceptance criteria (AC). Technical design, technical solution, subtasks, and checklists are out of scope.

Detail:
- [fr.md](fr.md) — functional requirements and AC, per feature, with **Decision** and **Technical** lines.
- [nfr.md](nfr.md) — non-functional requirements and success measures.
- [memlog.md](memlog.md) — reading log, questions, answers, clarifications.
- [confirm-po.md](confirm-po.md) — business items (the user as PO).
- [confirm-tech.md](confirm-tech.md) — technical items (the user as tech lead).
- [sources/](sources/) — verbatim copies of IDEA and CHAT.

**Source tags:** **S** = IDEA text. **D** = decision from CHAT (C#). **P** = our proposal, waiting for approval (Q# or T#). **?** = open.

## Goal

The user wants a factory of AI agents that turns a BMAD Blueprint into a finished, high-quality product on GitHub, so the user can stop running many agent sessions by hand. [S, D C2, C3]

- The user makes the Blueprint with BMAD-METHOD: intent, PRD, spec, architecture, technical design. [S, D C6]
- The factory splits it, builds it story by story, reviews each PR against the Blueprint, merges approved PRs to a staging branch, and reports each finished epic. [S, D C7, C8]
- The factory asks the user only when the documents and the team cannot answer. It asks in plain words. [S]
- The factory studies its own history every day and proposes how to get better. The user approves each change. [S, D C9, D Q24]
- Boundary: the factory does not create the Blueprint, does not deploy to production, and does not plan the user's own work. The user does these. [D C14]

## Why

Today the user runs many agent sessions at once. Each one needs the user to switch in, wait, and watch. Output went up, focus went down (V-FOCUS). The user wants to spend focus on one clear Blueprint and let the factory do the rest. [D C2]

What the user cares about most (IDEA "Best practices"): [S]
- Say clearly what you care about. The more the agent understands, the better the result.
- Think clearly, and build that clear thinking into the product.

V-SKILL gives the same message: models cannot read the user's mind, so the factory must treat communication as its core skill. [P]

## Users

| User | Needs |
| --- | --- |
| The user (TanNT, only human; a developer who does not read the project code) | Hand over a Blueprint, answer short questions that quote the code they are about (clear in under 30 seconds), test each finished feature, approve factory changes. Never needs to watch the factory in detail. [S, D C4] |

Agent roles inside the factory (not users):

| Role | Job | Tag |
| --- | --- | --- |
| PO agent | Splits the Blueprint into epics and stories; opens Blueprint PRs about scope | D C7, C10 |
| Architect agent | Opens Blueprint PRs about design | D C10 |
| Leader (one for the whole factory) | Takes supervisor comments; asks why, or replans the labs; reports finished features | S, D Q6 |
| Lab agents (dev agent, app validator) | Build one story: plan, code, test, self-review; the app validator uses the app like a user | S, D Q7 |
| Supervisor | Reviews each PR against the Blueprint and plan; comments | S |
| Administrator | Studies history, diaries, metrics; interviews agents; researches; writes proposals | S |

May ask the user: the leader, the supervisor and the administrator. The PO agent and the Architect agent reach the user only through Blueprint PRs (Q15).

## Agent structure

Who works where, who reports to whom, and how the user and the factory meet. GitHub is the only place where the user and the factory meet (C12). Decisions behind it: Q1, Q6, Q7, Q10, Q15, Q17, Q24, Q28, C18.

![AI Software Factory — agent structure](diagrams/agent-structure.svg)

How to read it:
- Arrows inside the factory show work moving: Blueprint → PO agent → Leader → labs → Supervisor → staging branch.
- Only the leader, the supervisor and the administrator ask the user (Q15). The PO agent and the Architect agent reach the user only through Blueprint PRs.
- Holdout scenarios go only to the app validators. The supervisor sees only the results (Q28).
- Dashed arrows: the administrator interviews the other agents (Q25).
- Red arrows: a send-back from the supervisor, and the holdout scenarios. Green arrow: an approved PR merges to the staging branch.
- Badges show who opens issues for the user, who opens PRs for the user, and who syncs the progress board.

## Escalation model

How an agent gets help (help ladder, FR-6.7). Each step has 5 minutes. A helper never stays silent: it answers, or says it needs more time. Decisions: C27, C28.

![AI Software Factory — escalation model](diagrams/escalation-model.svg)

## Flow

```
User makes Blueprint (BMAD) → user asks Claude Code to start the factory
  → PO agent splits into epics and stories → plan shows on GitHub board
  → user approves the split (Q3, proposal)
  → each lab takes one story: dev agent plans → codes → tests → self-reviews
  → app validator uses the app like a user and runs the holdout scenarios → PR
  → supervisor reviews PR against Blueprint + holdout results (Q28)
      → approved → merge to staging branch
      → sent back → leader asks why or replans → story goes round the loop again (1 cycle)
      → 5 cycles and still not approved → rescue request to user (GitHub issue)
  → feature (MVP or epic) done → leader reports to user in plain words
  → user tests release on staging
      → problem → new issue → back into the factory
      → right → user moves it on (Q13)
Every day: administrator reviews history and metrics → proposal PR → user merges or not
```

## Features

| # | Feature | Sources |
| --- | --- | --- |
| F1 | Start the factory from a Blueprint | CHAT (C5, C6), IDEA |
| F2 | Plan and split the Blueprint | CHAT (C7), V-DARK |
| F3 | Lab build loop | IDEA, RESEARCH |
| F4 | Supervisor review and fix cycles | IDEA, CHAT (C8, C11), V-DARK |
| F5 | Release on staging and user test | CHAT (C8), IDEA, V-DARK |
| F6 | Communication model | IDEA, CHAT (C12), V-SKILL, RESEARCH |
| F7 | Agent settings and memory (diaries, channels, wikis) | IDEA, RESEARCH |
| F8 | Self-improvement | IDEA, CHAT (C9, C10), V-HARNESS |
| F9 | Progress on GitHub | CHAT (C12), IDEA |

Not built: none. Ideas from V-ORG (registry, readiness scorecard, context lake, agent identity) are not in v1, except agent identity as a technical item (T11).

## Status values

No source defines status values. All rows are proposals.

| Field | Values | Source |
| --- | --- | --- |
| Story status | `planned`, `claimed`, `in review`, `changes asked`, `waiting for user`, `merged to staging`, `done` | P (T12) |
| User question status | `open`, `answered`, `default used`, `closed` | P (Q18 accepted; values proposed) |
| Proposal status | `proposed`, `merged`, `rejected`, `undone` | P (Q24 accepted; values proposed) |

## Key decisions

| Topic | Decision | Q |
| --- | --- | --- |
| Users | One user only | C4 |
| Start | A Claude Code skill starts the factory | C5 |
| Blueprint | Whole project: intent, PRD, spec, architecture, technical design | C6 |
| Split | PO agent splits into epics and stories | C7 |
| Merge | Supervisor-approved PRs merge to staging, not main; user tests the whole release; problems become issues | C8 |
| Administrator | Runs every day | C9 |
| Blueprint changes | Only by PR from PO or Architect agent, for the user | C10 |
| Holdout scenarios | Yes | C11 |
| Notifications | GitHub issues assigned to the user; board via `github-sync` | C12 |
| Measures | Interruptions, hands-off merges, holdout pass rate, accuracy, quality | C13 |
| Not in scope | Blueprint creation, production deploy, the user's own planning | C14 |
| Runs while away | Keeps working with Claude Code closed, while the computer is on | Q1 |
| Feature | What the user asks for: an MVP or an epic | Q4 |
| Leader | One for the whole factory | Q6 |
| Lab | One dev agent and one app validator | Q7 |
| Review cycle | Supervisor sends the work back to the start of the loop; 5 cycles, then rescue | Q10, C16, C26 |
| Who asks the user | Leader, supervisor, administrator; PO and Architect only through Blueprint PRs | Q15 |
| Holdout scenarios | App validator runs them; dev agent never sees them; supervisor sees results | Q28 |
| Notifications | Only when a decision or a rescue is needed; no daily limit | Q17 |
| Factory changes | The user approves every one; every merged change can be undone | Q24 |
| Framework | The factory uses BMAD-METHOD for project management and documents: Sofia-style PO, ticket tree, `bmad-build-auto` per story, leader as orchestrator | C18 |
| Other business rules | The user accepted all remaining proposals (Q2, Q3, Q5, Q8, Q9, Q11–Q14, Q16, Q18–Q23, Q25–Q27) | C17 |

## Biggest gaps

All business items are answered ([confirm-po.md](confirm-po.md)). Only technical items stay open ([confirm-tech.md](confirm-tech.md)). Top items:

1. How the factory keeps running with Claude Code closed (T1).
2. Where factory files live (T2).
3. Where holdout scenarios are kept so the dev agent cannot read them (T6).
4. The daily budget amount: a setting the user fills in (Q27).
