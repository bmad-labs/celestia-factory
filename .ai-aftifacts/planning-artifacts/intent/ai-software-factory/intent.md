# Celestia Factory (AI Software Factory) — Business Intent

Source: 4 main sources (IDEA, CHAT, BMAD-DOCS, CHAT-2) and 7 background sources (V-FOCUS, V-HARNESS, V-DARK, V-ORG, V-SKILL, RESEARCH, BMAD-V7). See [memlog.md](memlog.md). Decisions: [memlog.md](memlog.md) C1–C42.

Scope: business need, features, requirements, acceptance criteria (AC). Technical design, technical solution, subtasks, and checklists are out of scope.

Detail:
- [fr.md](fr.md) — functional requirements and AC, per feature, with **Decision** and **Technical** lines.
- [nfr.md](nfr.md) — non-functional requirements and success measures.
- [memlog.md](memlog.md) — reading log, questions, answers, clarifications.
- [confirm-po.md](confirm-po.md) — business items (the user as PO).
- [confirm-tech.md](confirm-tech.md) — technical items (the user as tech lead).
- [sources/](sources/) — verbatim copies of IDEA, CHAT and CHAT-2.

**Source tags:** **S** = IDEA text, or CHAT-2 text for F11–F17. **D** = decision from CHAT (C#). **P** = our proposal, waiting for approval (Q# or T#). **?** = open.

## Milestones

| Milestone | Scope | State |
| --- | --- | --- |
| Milestone 1 — MVP | F1–F10 on macOS, Claude Code and BMAD v6 (6.12.4); GitHub is the only place where the user and the factory meet | Released as v0.1.0 (C41) |
| Milestone 1.5 — First full run | One full Story by the factory, from Story file to merged PR, with real agents on a real repo | Next (README "Project status") |
| Milestone 2 — BMAD v7 | F11 | Intent only; Q29, T13 |
| Milestone 3 — OpenCode | F12 | Intent only; Q30, Q31, T14, T21 |
| Milestone 4 — Linux | F13 | Intent only; Q32, Q33, T15 |
| Milestone 5 — Slack and Telegram | F14 | Intent only; Q34–Q36, T18 |
| Milestone 6 — Sandbox image | F15 | Intent only; Q37–Q39, Q47, T16, T17 |
| Milestone 7 — Web UI | F16 | Intent only; Q40, Q41, T19 |
| Milestone 8 — Dynamic workflow and gates | F17 | Intent only; Q42–Q44, T20 |

The user set the order of Milestones 2–8 (C42). Roadmap: [`docs/roadmap.md`](../../../../docs/roadmap.md).

## Goal

The user wants a factory of AI agents that turns a BMAD Blueprint into a finished, high-quality product on GitHub, so the user can stop running many agent sessions by hand. [S, D C2, C3]

- The user makes the Blueprint with BMAD-METHOD: intent, PRD, spec, architecture, technical design. [S, D C6]
- The factory splits it, builds it story by story, reviews each PR against the Blueprint, merges approved PRs to a staging branch, and reports each finished epic. [S, D C7, C8]
- The factory asks the user only when the documents and the team cannot answer. It asks in plain words. [S]
- The factory studies its own history every day and improves itself. The user approves only changes to the budget, settings, permissions and workflows. [S, D C9, D Q24]
- Boundary: the factory does not create the Blueprint, does not deploy to production (unless the user turns it on; off by default, PRD FR-38), and does not plan the user's own work. The user does these. [D C14]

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
| Delivery Manager (one for the whole factory) | Takes review lead comments; asks why, or replans the labs; reports finished features | S, D Q6 |
| Lab agents (dev agent, app validator) | Build one story: plan, code, test, self-review; the app validator uses the app like a user | S, D Q7 |
| Review Lead | Reviews each PR against the Blueprint and plan; comments | S |
| Operations Director | Studies history, diaries, metrics; interviews agents; researches; writes proposals | S |

May ask the user: the delivery manager, the review lead and the operations director. The PO agent and the Architect agent reach the user only through Blueprint PRs (Q15).

## The cast

Display names come from a term set the user can change (C37, C38). Requirements keep the role names.

| Role | Teyvat (default) | Enterprise |
| --- | --- | --- |
| Operations Director | Asmoday | Operations Director |
| Review Lead | Neuvillette | Review Lead |
| Delivery Manager | Domain Keeper | Delivery Manager |
| PO agent | Nahida | Product Owner |
| Architect agent | Zhongli | Solution Architect |
| User | Phanes | Sponsor |
| Lab | Domain | Squad |
| Factory wiki | Irminsul | Knowledge Base |

Lab names and member names are generated by the delivery manager each time it creates a lab, using the naming prompt in the term set, and always differ (C39). Examples: Mondstadt (Albedo, Sucrose), Liyue (Keqing, Ganyu); Enterprise: Squad Alpha (Alpha Engineer, Alpha QA). Prompts and more examples: PRD §3.1.

## Agent structure

Who works where, who reports to whom, and how the user and the factory meet. GitHub is the only place where the user and the factory meet (C12). Decisions behind it: Q1, Q6, Q7, Q10, Q15, Q17, Q24, Q28, C18.

![Celestia Factory — agent structure](diagrams/agent-structure.svg)

How to read it:
- Arrows inside the factory show work moving: Blueprint → PO agent → Delivery Manager → labs → Review Lead → staging branch.
- Only the delivery manager, the review lead and the operations director ask the user (Q15). The PO agent and the Architect agent reach the user only through Blueprint PRs.
- Holdout scenarios go only to the app validators. The review lead sees only the results (Q28).
- Dashed arrows: the operations director interviews the other agents (Q25).
- Red arrows: a send-back from the review lead, and the holdout scenarios. Green arrow: an approved PR merges to the staging branch.
- Badges show who opens issues for the user, who opens PRs for the user, and who syncs the progress board.

## Escalation model

How an agent gets help (help ladder, FR-6.7). Each step has 5 minutes. A helper never stays silent: it answers, or says it needs more time. Decisions: C27, C28.

![Celestia Factory — escalation model](diagrams/escalation-model.svg)

## Flow

```
User makes Blueprint (BMAD) → user asks Claude Code to start the factory
  → PO agent splits into epics and stories → plan shows on GitHub board
  → user approves the split (Q3, proposal)
  → each lab takes one story: dev agent plans → codes → tests → self-reviews
  → app validator uses the app like a user and runs the holdout scenarios → PR
  → review lead reviews PR against Blueprint + holdout results (Q28)
      → approved → merge to staging branch
      → sent back → delivery manager asks why or replans → story goes round the loop again (1 cycle)
      → 5 cycles and still not approved → rescue request to user (GitHub issue)
  → feature (MVP or epic) done → delivery manager reports to user in plain words
  → user tests release on staging
      → problem → new issue → back into the factory
      → right → user moves it on (Q13)
Every day: operations director reviews history and metrics → proposal PR → review lead checks → merged and listed in the day's "Blueprint Changed" issue (budget, settings, permissions, workflows: user merges or not)
```

## Features

| # | Feature | Sources |
| --- | --- | --- |
| F1 | Start the factory from a Blueprint | CHAT (C5, C6), IDEA |
| F2 | Plan and split the Blueprint | CHAT (C7), V-DARK |
| F3 | Lab build loop | IDEA, RESEARCH |
| F4 | Review Lead review and fix cycles | IDEA, CHAT (C8, C11), V-DARK |
| F5 | Release on staging and user test | CHAT (C8), IDEA, V-DARK |
| F6 | Communication model | IDEA, CHAT (C12), V-SKILL, RESEARCH |
| F7 | Agent settings and memory (diaries, channels, wikis) | IDEA, RESEARCH |
| F8 | Self-improvement | IDEA, CHAT (C9, C10), V-HARNESS |
| F9 | Progress on GitHub | CHAT (C12), IDEA |
| F10 | Term settings | CHAT (C37–C40) |
| F11 | BMAD v7 support (Milestone 2) | CHAT-2 item 1, BMAD-V7 |
| F12 | OpenCode support (Milestone 3) | CHAT-2 item 2 |
| F13 | Linux support (Milestone 4) | CHAT-2 item 3 |
| F14 | Slack and Telegram channels (Milestone 5) | CHAT-2 item 4 |
| F15 | Sandbox image (Milestone 6) | CHAT-2 item 5, PRD NFR-2 |
| F16 | Web UI to manage the factory (Milestone 7) | CHAT-2 item 6 |
| F17 | Dynamic workflow and gates (Milestone 8) | CHAT-2 item 7 |

Not built in Milestone 1: none. Ideas from V-ORG (registry, readiness scorecard, context lake, agent identity) are not in v1, except agent identity as a technical item (T11).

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
| Merge | Review Lead-approved PRs merge to staging, not main; user tests the whole release; problems become issues | C8 |
| Operations Director | Runs every day | C9 |
| Blueprint changes | Only by PR from PO or Architect agent, for the user | C10 |
| Holdout scenarios | Yes | C11 |
| Notifications | GitHub issues assigned to the user; board via `github-sync` | C12 |
| Measures | Interruptions, hands-off merges, holdout pass rate, accuracy, quality | C13 |
| Not in scope | Blueprint creation, production deploy, the user's own planning | C14 |
| Runs while away | Keeps working with Claude Code closed, while the computer is on | Q1 |
| Feature | What the user asks for: an MVP or an epic | Q4 |
| Delivery Manager | One for the whole factory | Q6 |
| Lab | One dev agent and one app validator | Q7 |
| Review cycle | Review Lead sends the work back to the start of the loop; 5 cycles, then rescue | Q10, C16, C26 |
| Who asks the user | Delivery Manager, review lead, operations director; PO and Architect only through Blueprint PRs | Q15 |
| Holdout scenarios | App validator runs them; dev agent never sees them; review lead sees results | Q28 |
| Notifications | Only when a decision or a rescue is needed; no daily limit | Q17 |
| Factory changes | The user approves changes to the budget, settings, permissions and workflows; every merged change can be undone | Q24 |
| PR grades | Bronze, Silver, Gold; the user sets who merges each one; a failed check always stops the merge | FR-4.5 |
| Framework | The factory uses BMAD-METHOD for project management and documents: Sofia-style PO, ticket tree, `bmad-build-auto` per story, delivery manager as orchestrator | C18 |
| Other business rules | The user accepted all remaining proposals (Q2, Q3, Q5, Q8, Q9, Q11–Q14, Q16, Q18–Q23, Q25–Q27) | C17 |
| After the MVP | Seven milestones in the user's order: 2 BMAD v7, 3 OpenCode, 4 Linux, 5 Slack and Telegram, 6 sandbox image, 7 web UI, 8 dynamic workflow and gates | C41, C42 |

Milestones 3, 5, 7 and 8 change four Milestone 1 decisions. Each stays in force until its question is answered:

| Milestone 1 decision | Milestone | Q |
| --- | --- | --- |
| Start from a Claude Code skill (C5) | 3 — OpenCode (F12) | Q30, Q31 |
| GitHub is the only place where the user and the factory meet (C12) | 5 — Slack and Telegram (F14) | Q34–Q36 |
| No custom web UI (PRD §5) | 7 — Web UI (F16) | Q40, Q41 |
| Fixed story flow, five cycles, five-minute help steps (FR-3.1, FR-4.3, FR-6.7) | 8 — Dynamic workflow and gates (F17) | Q42–Q44 |

## Biggest gaps

Milestone 1: all items are answered. Milestones 2–8: business items in [confirm-po.md](confirm-po.md#4-after-mvp-milestone-questions), technical items in [confirm-tech.md](confirm-tech.md#after-mvp-milestone-items). Top items:

1. What the user can change in the workflow and gates, and what stays fixed (Q42, Q43).
2. Whether the user answers questions in Slack and Telegram, or is only notified there (Q34).
3. What the web UI can do, and who can open it (Q40, Q41).
4. BMAD v7 retires skills the factory calls today (T13).
