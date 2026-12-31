<div align="center">

<img src="docs/assets/banner.jpg" alt="Celestia Factory — a celestial factory on a floating island" width="100%">

# Celestia Factory

**An AI software factory ruled by Asmoday.**

Hand over a BMAD-METHOD Blueprint, and a court of agents builds, judges and ships it in their own Domains — calling on you only when it matters.

[![Status: MVP built](https://img.shields.io/badge/status-MVP%20built-green)](#project-status)
[![License: PolyForm Shield 1.0.0](https://img.shields.io/badge/license-PolyForm%20Shield%201.0.0-orange)](LICENSE)
[![Built on BMAD-METHOD](https://img.shields.io/badge/built%20on-BMAD--METHOD-6d28d9)](https://docs.bmad-method.org/)
[![Runs on Claude Code](https://img.shields.io/badge/runs%20on-Claude%20Code-d97706)](https://claude.com/claude-code)

</div>

---

> [!NOTE]
> Celestia Factory is built as an **MVP**: the requirements, architecture, design package and build plan are complete, and the 9 epics are implemented and tested. You can install and run it today. One milestone is still open: a complete Story built by the court end to end with real Agents on a real repository. See [Project status](#project-status) and the [live demo runbook](docs/demo/live-demo.md).

## Table of contents

- [Why Celestia Factory](#why-celestia-factory)
- [How it works](#how-it-works)
- [The agents](#the-agents)
- [Key concepts](#key-concepts)
- [Stack](#stack)
- [Project status](#project-status)
- [Roadmap](#roadmap)
- [Repository layout](#repository-layout)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Why Celestia Factory

Coding agents make developers faster, but running many agent sessions by hand burns focus: you switch between sessions, wait for them, and watch them all day. Adding more sessions only adds more switching.

Celestia Factory takes the opposite path: **more autonomy, not more parallel sessions.**

- **You spend your focus once** — on a clear Blueprint (intent, PRD, spec, architecture, technical design) made with [BMAD-METHOD](https://docs.bmad-method.org/).
- **The factory does the rest** — it plans, builds, tests and reviews every story, and merges only what is safe.
- **You are asked only when it matters** — a decision the team cannot make, or a rescue. Every question is understandable in under 30 seconds and quotes the code it is about.
- **Quality over speed** — every PR is checked against the Blueprint and against hidden holdout scenarios, not just "does it compile". The goal is a product that matches the Blueprint and stays maintainable, not vibe-coded output.
- **It improves itself** — a daily review studies what went wrong and proposes small, evidence-backed changes. The review lead checks each one before it merges. You approve only a change of your settings, the agent permissions or a workflow, unless you want to approve them all.

## How it works

<p align="center">
  <img src="docs/assets/how-it-works.svg" alt="How it works: Blueprint, plan and split, build in Domains, review and grade, staging, you test the release" width="900">
</p>

1. **Start.** Install once with `npx celestia-factory install`, which writes `celestia` to `~/.celestia/<owner>-<name>/bin/`; add that folder to your `PATH`, or call the file by its full path. Then run `celestia start` in your project. A small Python runner starts under launchd, opens one Claude Code session per agent in tmux, and shows them all in one iTerm2 window (one tab per agent). The runner keeps the factory going after you close the window.
2. **Plan.** The PO agent reads the Blueprint, writes back what it understood and the gaps it found, and splits the work into epics and stories (BMAD-METHOD format). You approve the split once.
3. **Build.** Each story goes to a Domain (a lab): one agent writes the code, a second agent uses the app like a real user and runs the holdout scenarios.
4. **Review.** The review lead reviews the whole PR, with one inline comment per finding, and gives it a **PR Grade**:
   - **Gold** — merges to the staging branch automatically by default.
   - **Silver** — a risk flag was raised (for example a breaking API change); by default you review it first. Two settings say who approves Gold and Silver.
   - **Bronze** — a check failed; it goes back to the Domain.
5. **Release.** When a feature is done, you get a short report. You test it on the staging branch like a customer; anything wrong becomes a new story. You move tested releases to `main` yourself, or turn on a setting that lets the factory do it (and deploy) after your "yes".
6. **Improve.** Every day the operations director reads the factory's history, interviews the agents, researches best practice, and opens small improvement PRs. The review lead checks each one and the factory merges it; a change of your settings, the agent permissions or a workflow waits for you.

<p align="center">
  <img src=".ai-aftifacts/planning-artifacts/intent/ai-software-factory/diagrams/agent-structure.svg" alt="Agent structure of Celestia Factory" width="900">
</p>

## The agents

Agent names come from a **term set** you choose in the settings. Two ship with the factory — **Teyvat** (default) and **Enterprise** for professional environments — and you can write your own.

| Role | Teyvat | Enterprise | Responsibility |
|---|---|---|---|
| Operations Director | **Asmoday** | Operations Director | Daily review of the whole factory, agent interviews, research, improvement proposals; keeps the factory wiki. |
| Review Lead | **Neuvillette** | Review Lead | Reviews every PR against the Blueprint and assigns its PR Grade. |
| Delivery Manager | **Domain Keeper** | Delivery Manager | Runs all Domains, picks the next story, checks every Domain every 15 minutes, escalates when the team is stuck. |
| PO agent | **Nahida** | Product Owner | Splits the Blueprint into epics and stories; proposes Blueprint changes as PRs. |
| Architect agent | **Zhongli** | Solution Architect | Answers design questions; proposes design changes as PRs. |
| Dev agent | generated | generated | The only agent that writes code for a story. |
| App validator | generated | generated | Uses the app like a user and runs the holdout scenarios. |
| You | **Phanes** | Sponsor | Owns the Blueprint, answers escalations, tests each release. |

Domain names and member names are **generated by the delivery manager** at the start of each epic, from a naming prompt in the term set, and are never reused within a project. Example output: *Mondstadt — Albedo / Sucrose*, *Liyue — Keqing / Ganyu*; in the Enterprise set: *Squad Alpha — Alpha Engineer / Alpha QA*.

## Key concepts

| Concept | What it means |
|---|---|
| **Blueprint** | Your BMAD-METHOD planning documents for the whole project. The factory never edits it directly; changes arrive as PRs, and your settings say which of them you merge. |
| **Holdout scenarios** | Checks you write that the dev agent never sees, so it cannot build only to pass them. A Claude Code permission rule and a tripwire hook keep them from the dev agent. They stay plain files, so the git history still shows them; reading that history on purpose is forbidden. |
| **PR Grade** | Gold / Silver / Bronze, given before merge. Decides whether a PR merges alone or needs you. |
| **Readiness Grade** | Gold / Silver / Bronze for the whole repo, re-graded after every merge. A drop adds a fix story automatically. |
| **Help ladder** | How an agent gets help: look it up → ask its Domain → ask the delivery manager → delivery manager escalates to a higher agent or to you. Each step has 5 minutes; a helper that needs longer must say so, never stay silent. |
| **Handover** | The delivery manager and the review lead restart with a fresh session before each epic, after writing a handover note in their diary. |
| **Memory** | Each agent keeps a diary; each Domain shares a lab wiki; the factory wiki (Irminsul) is curated by the operations director and published to `docs/wiki/` on the staging branch, so it ships with each release. Every agent saves one last time before any shutdown. |
| **Active compaction** | The runner watches each session's context. Before it gets full, the runner asks the agent to write a checkpoint, sends `/compact`, then tells the agent to read its diary and checkpoint back. |
| **`celestia` CLI** | The only way an agent talks to the factory: messages, inbox, diary, wiki, help requests. Each agent sees only its own role's commands. The runner is the only writer of the factory state (`.factory/` on branch `factory/state`). |
| **Protected files** | The Blueprint, holdout scenarios, factory rules, agent settings, term sets, skills, CI and hook settings. Agents change them only through a PR, enforced by hooks and permissions. A change of your settings, the agent permissions or a workflow waits for you; the rest merges as your settings say. |

<p align="center">
  <img src=".ai-aftifacts/planning-artifacts/intent/ai-software-factory/diagrams/escalation-model.svg" alt="Escalation model (help ladder)" width="900">
</p>

## Stack

These versions are fixed in the [architecture spine](.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md#stack). The first version runs on macOS only.

| Tool | Version | Used for |
|---|---|---|
| [Claude Code](https://claude.com/claude-code) | 2.1.308 (pinned, own install) | every agent runs as its own Claude Code session |
| [Python](https://www.python.org/) | 3.14 | the runner, the `celestia` CLI and the hooks |
| [uv](https://docs.astral.sh/uv/) | >= 0.11 | runs the runner and the scripts |
| [tmux](https://github.com/tmux/tmux) | >= 3.6b | keeps the agent sessions alive |
| [iTerm2](https://iterm2.com/) | >= 3.6.10 | the window you watch the factory in |
| [BMAD-METHOD](https://docs.bmad-method.org/) | 6.12.4 | planning documents, stories and the unattended build workflow |
| [GitHub CLI `gh`](https://cli.github.com/) | >= 2.103 | issues, PRs, checks and the progress board |
| [Node.js](https://nodejs.org/) | 26 LTS | the installer only |

## Project status

| Phase | Status |
|---|---|
| Intent (business requirements) | ✅ Done |
| PRD (product requirements) | ✅ Done |
| Architecture (spine and decisions) | ✅ Done |
| Design package (C4, contracts, data model, sequences) | ✅ Done |
| Build plan (epics and stories for the factory itself) | ✅ Done — 9 epics, 110 stories |
| MVP implementation (all 9 epics, installer, runtime, skills, hooks) | ✅ Done |
| Automated tests and UAT evidence | ✅ Done — unit, e2e, UAT cases and run evidence under `tests/` |
| Open deferred items | 📋 Tracked in [`.ai-aftifacts/implementation-artifacts/deferred-work.md`](.ai-aftifacts/implementation-artifacts/deferred-work.md) |
| First end-to-end factory run (full Story by the court on a real repo) | 🔜 Next milestone — see [live demo runbook](docs/demo/live-demo.md) |
| Milestones 2–8 (after the MVP) | 📝 Intent written, questions open — see [Roadmap](#roadmap) |

## Roadmap

<p align="center">
  <img src="docs/assets/roadmap-compact.svg" alt="Roadmap: 1 MVP (released v0.1.0), 2 BMAD v7, 3 OpenCode, 4 Linux, 5 Slack and Telegram, 6 Sandbox image, 7 Web UI, 8 Dynamic workflow and gates" width="100%">
</p>

Details and open questions: [`docs/roadmap.md`](docs/roadmap.md). Requirements: features F11–F17 in the [business intent](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/intent.md#milestones).

## Repository layout

```
.
├── installer/                           # Node 26 installer: npx celestia-factory install, stack presets
├── runtime/
│   ├── VERSION                          # Runtime version (0.1.0)
│   ├── celestia/                        # Python 3.14 package: Clean Architecture + Modular
│   │   ├── apps/                        # cli_app, runner_app, hook_app, statusline_app, quality_app, factory_exec
│   │   ├── modules/                     # auth, control, sessions, delivery, story, guarding, reading, …
│   │   └── shared/                      # domain, api/impl, transports (rpc, cli, hooks, timers), config, files
│   ├── config/                          # Default factory.toml, profiles, term-sets
│   └── settings/                        # Per-Role Claude Code settings templates
├── skills/                              # factory + 7 factory-<role> skills
├── bmad-custom/                         # BMAD overrides installed per product
├── workflows/                           # GitHub Actions quality workflow
├── tests/                               # e2e, smoke, workflows and UAT (plan, cases, evidence runs)
├── tools/                               # Repository automation
├── .ai-aftifacts/
│   ├── planning-artifacts/
│   │   ├── epics.md                     # Build plan: 9 epics, 110 stories with acceptance criteria
│   │   ├── intent/ai-software-factory/  # Business intent, requirements, decisions, diagrams
│   │   ├── prds/prd-…-2026-10-29/       # PRD, addendum, research and review reports
│   │   └── architecture/architecture-…-2026-10-29/
│   │       ├── ARCHITECTURE-SPINE.md    # Architecture decisions (AD-1 …)
│   │       ├── designs/                 # Design package: C4, records, APIs, data model, sequences, pipeline
│   │       ├── research/ reviews/       # Research notes and architecture reviews
│   │       └── diagrams/                # Runtime and dependency views
│   └── implementation-artifacts/        # Story specs, build/verify/UAT/retro reports, deferred work
├── .knowledge-base/technical/           # Engineering guides: Clean Architecture, coding and testing standards
├── .claude/skills/                      # Claude Code skills (BMAD-METHOD and others)
├── .agents/skills/                      # Shared agent skills (github-sync, to-wiki, …)
├── _bmad/                               # BMAD-METHOD installation and configuration
├── _input/                              # Source material: video notes and BMAD-METHOD references
├── docs/                                # Assets, GitHub App setup and live demo runbook
├── AGENTS.md                            # Instructions for coding agents working in this repo
└── LICENSE
```

## Documentation

- **Business intent** — [`intent.md`](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/intent.md), with functional ([`fr.md`](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/fr.md)) and non-functional ([`nfr.md`](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/nfr.md)) requirements
- **PRD** — [`prd.md`](.ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/prd.md) and its [`addendum.md`](.ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/addendum.md) (technical notes, BMAD-METHOD mapping, technical decisions)
- **Decisions** — every decision and its reason: [intent log](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/memlog.md), [PRD log](.ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/.memlog.md), [architecture log](.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/.memlog.md)
- **Architecture** — [`ARCHITECTURE-SPINE.md`](.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md): the decisions that keep every part consistent, with the [runtime view](.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/diagrams/runtime-view.svg)
- **Design package** — [`designs/README.md`](.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md): terms, records, APIs, decisions D1–D31 and open items, then one folder each for C4, project structure, records, the `celestia` CLI and runner socket, outside calls (`gh`, git, tmux, macOS), Claude Code hooks, the data model, sequences and the story pipeline
- **Build plan** — [`epics.md`](.ai-aftifacts/planning-artifacts/epics.md): 9 epics and 110 stories for the MVP, each with Given/When/Then acceptance criteria that cite the PRD (`FR-n`) and the architecture (`AD-n`)
- **Research** — [landscape of comparable systems](.ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/research-landscape.md), [architecture research](.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/research/) and its [backlog](.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/research-backlog.md)
- **Engineering guides** — [`.knowledge-base/technical/`](.knowledge-base/technical/): Clean Architecture and the coding and testing standards the factory code follows
- **Setup** — [Setup guide](docs/setup-guide.md): every step from an empty repo to a running Factory; [GitHub App setup](docs/setup-github-app.md): create the Factory App, install it, put its key in the keychain, and fill the settings
- **Live demo** — [`docs/demo/live-demo.md`](docs/demo/live-demo.md): runbook, exact commands and claims for a live demo
- **Roadmap** — [`docs/roadmap.md`](docs/roadmap.md): Milestone 1 (MVP), Milestones 2–8 in order, and the later list
- **Tests and UAT** — [`tests/uat/test-plan.md`](tests/uat/test-plan.md) and [`tests/uat/testcases/`](tests/uat/testcases/): case plan, Given/When/Then cases and evidence runs

## Contributing

The project is in the MVP stage; the next milestone is the first complete end-to-end court run on a real repository. Ideas, critique and bug reports are welcome:

1. Open an issue to discuss a requirement, a risk, a bug, or a better approach before writing code.
2. Reference the requirement you are discussing by its ID (for example `FR-33` or `NFR-2`) and the Story or report when one exists.
3. For changes, open a pull request with a short summary first and the details below it — the same style the factory itself uses.
4. By contributing, you agree that your contribution is licensed under the same terms as the project ([PolyForm Shield 1.0.0](LICENSE)) and that the maintainer may also offer it under a commercial license.

## Acknowledgements

### Special thanks

Celestia Factory would not exist without the ideas shared by these creators. Thank you for the inspiration.

- **[Cole Medin](https://www.youtube.com/@ColeMedin)** — for showing what a real AI software factory looks like, and why the "dark factory" fails. These videos shaped the factory loop, the holdout scenarios, the manager agent, harness engineering and the focus problem this project tries to solve:
  - [AI Makes Us WAY Faster but Fries Our Focus](https://www.youtube.com/watch?v=zj1TJlP7c9Y)
  - [My AI Dark Factory Dream Is Dead](https://www.youtube.com/watch?v=GQatuTWSRqY)
  - [Run Your AI Software Factory Like a Real Engineering Org](https://www.youtube.com/watch?v=tNKmMhiOw9w)
  - [Let Your AI Agent Do ITS OWN Harness Engineering](https://www.youtube.com/watch?v=TVhhmhvCovg)
- **[Nate Herk](https://www.youtube.com/@nateherk)** — for hosting the conversation that put communication at the center of working with agents: [Matt Pocock: The Most Valuable Skill to Learn in the Age of AI](https://www.youtube.com/watch?v=Z8lf5oWKfj0).
- **[Matt Pocock](https://www.aihero.dev/)** — for the idea that the most valuable skill with AI is communication: say what you care about, surface unknown unknowns, and care about the environment the agent works in. This shaped the factory's communication model and its focus on quality over vibe coding.

### Also built on

- [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) — the planning and build framework the factory runs on.
- Andrej Karpathy's "LLM wiki" pattern, used for the factory's shared memory.
- Character and place names in the Teyvat term set are references to *Genshin Impact*. Genshin Impact and its characters are trademarks of HoYoverse (COGNOSPHERE PTE. LTD.). This project is a fan-inspired, non-commercial reference and is not affiliated with or endorsed by HoYoverse.

## License

Celestia Factory is **source-available**, not open source. It is released under the [PolyForm Shield License 1.0.0](LICENSE).

| You may, free of charge | You need a commercial license to |
|---|---|
| Use it for personal, study and research work | Sell or resell Celestia Factory, in whole or in part |
| Use it inside a company for commercial work, including client projects | Offer a product or service that competes with Celestia Factory |
| Read, change and share it, with the license and its notices | Offer a product the licensor provides using Celestia Factory |

**Commercial license:** open an issue titled **"Commercial license"** in this repository and describe your use. You will get a reply about terms.

Third-party components keep their own licenses: BMAD-METHOD (`_bmad/`, `.claude/skills/bmad-*`) and the skills from `bmad-labs/skills` listed in `skills-lock.json`. Versions published before this license change remain under the license they were published under, for those who received them.

This summary is for convenience; the [LICENSE](LICENSE) file is what applies.
