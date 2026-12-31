---
title: Celestia Factory (AI Software Factory)
status: final
created: 2026-10-29
updated: 2026-10-30
---

# PRD: Celestia Factory
*An AI software factory ruled by Asmoday. Repo: `celestia-factory`.*

## 0. Document Purpose

This PRD is for TanNT, the only User, and for the BMAD-METHOD workflows that come next (architecture, technical design, epics). It describes what the Factory must do, not how it is built. Technical choices and research live in `addendum.md`. Terms in §3 Glossary are used exactly; no synonyms. Guesses are tagged `[ASSUMPTION]` inline and listed in §10. Business decisions come from the intent set at `.ai-aftifacts/planning-artifacts/intent/ai-software-factory/` (Q#, C# and T# references point to its `memlog.md` and `confirm-tech.md`).

Inputs: the User's factory idea (inline brief), BMAD-METHOD docs ("Choose a Planning Path", "Build a Change", "Autonomous Development Loops") with four screenshots under `_input/bmad-method/`, five video summaries under `_input/videos/` ("AI Makes Us WAY Faster but Fries Our Focus", "Let Your AI Agent Do ITS OWN Harness Engineering", "My AI Dark Factory Dream Is Dead", "Run Your AI Software Factory Like a Real Engineering Org", "The Most Valuable Skill to Learn in the Age of AI"), nine diagram frames from those videos, and `research-landscape.md`.

## 1. Vision

Today the User runs many agent sessions at once. Each session needs the User to switch in, wait, and watch. Output went up, but focus went down. The agents are good enough to run in parallel, but not good enough to run alone. More sessions only add more switching.

The AI Software Factory turns that around. The User spends focus on one thing: a clear Blueprint, made with BMAD-METHOD. The Factory takes the Blueprint and delivers working, reviewed code to GitHub, Feature by Feature. Inside, Agents work like a small engineering org: Labs build, a Delivery Manager coordinates, a Review Lead checks the work against the Blueprint, and an Operations Director studies how the Factory runs and proposes how to make it better. Agents find answers in the Blueprint and the Wikis first, solve problems as a team, choose the best approach together, and ask the User only when they truly cannot decide.

The goal is not speed for its own sake. The goal is a product that matches the Blueprint and is built to last, not vibe-coded. Models cannot read the User's mind, so the Factory treats clear communication as its core skill. It follows the User's two working rules: say clearly what you care about, and think clearly and build that clear thinking into the product. It states what it understood before it builds, records every decision where the User can see it, and contacts the User in plain words only when a decision or a rescue is needed.

## 2. Target User

### 2.1 Jobs To Be Done

- **Functional:** Turn a finished Blueprint into merged, tested code without the User driving each step.
- **Emotional:** Get focus back. Work on one thing at a time; stop feeling guilty while agents wait.
- **Contextual:** Hear from the Factory only when a decision or a rescue is needed, not every few minutes.
- **Trust:** Know the result matches the Blueprint, and see why each decision was made, without reading every file.
- **Growth:** Have a Factory that gets better each week from its own history.

### 2.2 Non-Users (v1)

- Teams or other people. The Factory serves one User.
- People who want to skip planning and "just build it". The Factory needs a Blueprint.

### 2.3 Key User Journeys

- **UJ-1. TanNT hands over a Blueprint.** TanNT finishes the intent, PRD, architecture and technical design with BMAD-METHOD, writes the Holdout Scenarios, opens Claude Code in the repo, and asks it to start the Factory. The PO Agent reads the Blueprint, writes back in plain words what it understood and which gaps it found, and splits the Blueprint into Epics and Stories. The plan shows up on the GitHub Progress Board. TanNT approves the split once, then goes back to other work.
- **UJ-2. TanNT answers only real decisions.** TanNT gets a GitHub notification only when the Factory needs a decision or a rescue. The Escalation is short, quotes the code it is about, and gives a recommendation and a default. TanNT understands it in under 30 seconds and answers in a few minutes. The Factory continues; status updates never notify TanNT. **Edge case:** if TanNT does not answer before the deadline, the Factory uses the default only when the Escalation marks the default as safe; otherwise that Story waits and other work continues.
- **UJ-3. TanNT tests a finished Feature on the Staging Branch.** The Delivery Manager reports "The MVP is done" in plain words. TanNT uses the app on the Staging Branch like a customer. Three things feel wrong; TanNT files three short GitHub issues. The Factory picks them up as new Stories.
- **UJ-4. TanNT reviews what the Operations Director changed.** The Operations Director may open a small PR: "Review Cycles doubled on UI Stories; add a screenshot check to the Lab." It links the evidence. The Review Lead approves it and the runner merges it. TanNT reads the day's issue "Blueprint Changed", which lists every change of that day in plain words, and writes there to undo one. A Blueprint change shows there with a diagram. A change to the budget, a setting, a permission or a workflow waits until TanNT merges it.

## 3. Glossary

- **User** — TanNT, the one human who owns the Blueprint and answers Escalations. A developer who reads code well, but who does not read the Factory's code or the project code.
- **Blueprint** — The planning documents for one project: intent, PRD, spec, architecture, technical design. Made by the User with BMAD-METHOD. Read-only to the Factory except through Blueprint Change PRs. Holdout Scenarios belong to the Blueprint but are kept apart from the documents other Agents read.
- **User Priorities** — A short file where the User writes what the User cares about most. Every Agent reads it.
- **Factory** — The whole system of Agents, Labs, rules and files that turns a Blueprint into merged code.
- **Agent** — One AI worker with one Role, one Agent Profile and one Diary.
- **Role** — The job an Agent does: PO, Architect, Delivery Manager, Dev Agent, App Validator, Review Lead, Operations Director.
- **Agent Profile** — Per-Role settings: model, effort level, and context compaction threshold.
- **Term Set** — A User setting that gives display names to the fixed Roles, the Factory, its Wiki and the User, and holds the naming prompt the Delivery Manager uses to generate Lab and Lab member names. Ships as Teyvat and Enterprise (§3.1, FR-37).
- **Initiative** — The BMAD-METHOD folder that holds one project's planning documents and its Epics, Stories and tickets.
- **Feature** — What the User asks for. It can be an MVP or an Epic.
- **Epic** — A group of Stories.
- **Story** — One unit of work with a problem statement, acceptance criteria and dependencies. It is one BMAD-METHOD ticket, one GitHub issue and one PR.
- **Ticket Tree** — The BMAD-METHOD record of Epics and Stories, their build order and their status. The source of truth for the plan.
- **Release** — One finished Feature, merged on the Staging Branch, ready for the User to test.
- **PO Agent** — Plays the BMAD-METHOD Product Owner role: writes requirements, splits the Blueprint into Epics and Stories in the Ticket Tree, keeps the plan, proposes Blueprint Change PRs about scope.
- **Architect Agent** — Answers technical-design questions from the Blueprint, proposes Blueprint Change PRs about design.
- **Lab** — One Dev Agent and one App Validator. A Lab builds one Story at a time and keeps working Story after Story.
- **Dev Agent** — The only Agent that writes code for a Story.
- **App Validator** — Uses the app like a user would, checks the Story's acceptance criteria, and runs the Holdout Scenarios.
- **Delivery Manager** — The one Agent that runs all Labs for the whole Factory. Plans work, routes Review Lead comments, checks Factory health, reports finished Features to the User.
- **Review Lead** — Reviews each PR against the Blueprint, the Story and the Holdout Scenario results. Approves or sends it back.
- **Operations Director** — Studies the Factory's history and metrics every day and writes Proposals.
- **Review Cycle** — The Review Lead sends the work back to the start of the Lab loop, and the Story goes through build, app validation and review again.
- **Holdout Scenario** — A check the User writes (the PO Agent may draft some for the User to approve). The App Validator runs it; the Review Lead sees only the results; the Dev Agent never sees it.
- **Staging Branch** — The branch where approved PRs merge. Never `main`; a Release reaches `main` only as FR-38 says.
- **Readiness Grade** — Bronze, Silver or Gold for the repo: how ready it is for the Factory to work alone. Re-graded after every merge to the Staging Branch; a drop adds fix Stories (FR-32).
- **PR Grade** — Bronze, Silver or Gold for one PR, given before merge: by default Gold merges automatically, and Silver and Bronze wait for the User. A PR with a failed check is Bronze and never merges; it goes back to its Agent (FR-33).
- **Channel** — A file in `.factory/` that holds one conversation between Agents (e.g. `general`, `dev-to-validator`). It lists its member Agents and whether it is public (any Agent can join) or private (members only).
- **Diary** — An Agent's own folder: a dated journal, decisions with reasons, and lessons learned.
- **Agent Memory** — The short, lasting notes an Agent loads at the start of every session (lessons, working preferences). Kept in its Diary folder.
- **Handover Note** — The Diary entry the Delivery Manager or the Review Lead writes before its restart at each Epic boundary: everything its next session must carry on (FR-35).
- **Wiki** — Shared memory in Karpathy LLM-wiki style. One per Lab, one for the Factory. Each Wiki has one Curator.
- **Curator** — The one Agent that keeps a Wiki consistent (index, links, duplicates, lint): the Delivery Manager for the shared Lab Wikis; the Librarian for the Factory Wiki.
- **Librarian** — The owner of the Factory Wiki. Other Agents send it Wiki Proposals (files); only the Librarian adds them to the Factory Wiki. The Operations Director is the Librarian.
- **Help Request** — An Agent's request for help inside the Factory: what is blocked, what it tried, where it looked, options, recommendation, status. It moves up the help ladder (FR-34).
- **Escalation** — A structured question to the User: plain-words question, context, options, recommendation, default, deadline. The last step of the help ladder.
- **Login Session** — One pending `claude auth login` run: its authorize URL, its start time and its deadline. The User alone completes it.
- **Inbox** — The set of open Escalations and Release reports, each assigned to the User on GitHub. An Escalation about a PR is a comment on that PR; every other item is a GitHub issue.
- **Decision Record** — A recorded answer from the User: the User's words (for example "yes"), where the User said them, and the Agent that recorded them. The only thing that counts as User approval (FR-18).
- **Proposal** — An Operations Director PR that changes Factory rules, Agent Profiles or skills.
- **Blueprint Change PR** — A PR from the PO Agent or Architect Agent that changes the Blueprint. Its PR Grade says who merges it (FR-33).
- **Protected Files** — The Blueprint, Holdout Scenarios, User Priorities, Factory rules, Agent Profiles, Term Sets, the Quality Contract, skills, CI workflows, and Claude Code permission and hook settings. Agents change them only through a PR the User merges.
- **Quality Contract** — A Protected file per product repo that lists the deterministic quality checks and their thresholds (NFR-5).
- **Progress Board** — The GitHub Project that shows Epics, Stories and status. The runner fully syncs it with the Factory board sync after each merged Plan PR; the Delivery Manager updates Story status on it (FR-6).

### 3.1 Display names (Term Sets)

Requirements use the Role names above. What Agents, Channels, diagrams, reports and messages to the User *show* comes from the active Term Set (FR-37). Two Term Sets ship with the Factory; the User can add their own.

| Role / term | **Teyvat** (default) | **Enterprise** |
|---|---|---|
| Factory | Celestia Factory | Software Factory |
| Operations Director | Asmoday | Operations Director |
| Review Lead | Neuvillette | Review Lead |
| Delivery Manager | Domain Keeper | Delivery Manager |
| PO Agent | Nahida | Product Owner |
| Architect Agent | Zhongli | Solution Architect |
| User | Phanes | Sponsor |
| Lab | Domain | Squad |
| Factory Wiki | Irminsul | Knowledge Base |

Lab names and member names are not fixed. The Delivery Manager generates them with the Term Set's naming prompt each time it creates a Lab (FR-37). The naming prompts that ship:

- **Teyvat:** "Name this Domain after a nation, city or landmark of Teyvat that no Domain in this project has used yet. Pick two Genshin Impact characters tied to that place who have not been used in this project: the first, a maker or builder, is the Dev Agent; the second, a careful checker, detective or enforcer, is the App Validator. Never use the fixed Role names (Asmoday, Neuvillette, Nahida, Zhongli). If every fitting place or character is already used, invent a new place or character that fits Teyvat's world: its nations, elements and cultures. Give one line on why each fits."
- **Enterprise:** "Name this Squad with a short, neutral codename (for example a NATO phonetic word or a star name) not used yet in this project. Name its members `<Squad> Engineer` and `<Squad> QA`."

Example names these prompts can produce:

| # | Teyvat: Domain — Dev Agent / App Validator | Enterprise: Squad — Dev Agent / App Validator |
|---|---|---|
| 1 | Mondstadt — Albedo / Sucrose | Alpha — Alpha Engineer / Alpha QA |
| 2 | Liyue — Keqing / Ganyu | Bravo — Bravo Engineer / Bravo QA |
| 3 | Inazuma — Yoimiya / Shikanoin Heizou | Charlie — Charlie Engineer / Charlie QA |
| 4 | Sumeru — Alhaitham / Cyno | Delta — Delta Engineer / Delta QA |
| 5 | Fontaine — Freminet / Clorinde | Echo — Echo Engineer / Echo QA |
| 6 | Natlan — Kinich / Chasca | Foxtrot — Foxtrot Engineer / Foxtrot QA |
| 7 | Snezhnaya — Tartaglia / Arlecchino | Golf — Golf Engineer / Golf QA |

Why the Teyvat names: Asmoday rules space and creates dimensions (the Factory and its Domains); Neuvillette is the Chief Justice (judges every PR); Nahida is the God of Wisdom (reads the Blueprint deeply); Zhongli is the God of Contracts who built Liyue (guards the design); in each Domain, the first member builds and the second checks (for example Albedo the alchemist and Sucrose, the careful assistant; Heizou the detective; Cyno the Mahamatra). Product name: **Celestia Factory**; repo `celestia-factory`.

## 4. Features

### 4.0 Run on BMAD-METHOD

**Description:** The Factory does not invent its own project management or document formats. It follows BMAD-METHOD, the framework the User already uses to make the Blueprint. The Blueprint is a BMAD-METHOD project-sized plan. The PO Agent turns it into a BMAD-METHOD Ticket Tree. Each Lab builds one Story with the BMAD-METHOD build workflow. The Delivery Manager plays the BMAD-METHOD orchestrator role: it picks the next ready Story and marks Stories done. The Factory adds only what BMAD-METHOD does not have: the Review Lead, the App Validator, Holdout Scenarios, Channels, Wikis and the Operations Director. Realizes UJ-1, UJ-3.

#### FR-29: BMAD-METHOD documents and planning
The Factory reads and writes planning documents in BMAD-METHOD formats and folders.
- The Blueprint is read from the BMAD-METHOD Initiative folder.
- The Factory supports both BMAD-METHOD v6.12.4 flows, mixed in one project. The PO Agent picks the flow for each requirement and records why:
  - **Quick flow** for smaller work: a `bmad-spec` spec folder (`SPEC.md`, an ordered `stories.yaml`, and one story spec file per Story that holds its status).
  - **Project flow** for larger work: `epics.md`, `sprint-status.yaml`, one compiled epic context per Epic, and one story spec file per Story (Initiative → Epics → Stories → build per Story → integrate → retrospective).
- The PO Agent writes requirements and slices them into Stories in the Ticket Tree, in build order, in the format of the chosen flow. One Factory file lists every work unit (an Epic or a spec folder) with its flow, and every Story across both flows in one build order, with the Factory's own fields (dependencies, code areas, Blueprint links, kind). BMAD files keep BMAD's format.
- Each work unit counts as an Epic for split approval (FR-5), the retrospective (FR-31) and the restart (FR-35).
- Plans, deferred work and retrospectives land where BMAD-METHOD puts them, so the User can open them with normal BMAD-METHOD tools.

#### FR-30: BMAD-METHOD build per Story
Each Lab builds one Story per run with the BMAD-METHOD unattended build workflow.
- Story status follows BMAD-METHOD v6.12.4 values: `draft`, `ready-for-dev`, `in-progress`, `in-review`, `blocked`, `done`.
- A Lab run ends at `in-review` or `blocked`. A Lab never marks a Story `done`.
- A Story becomes `done` only through the merge the Delivery Manager requests: after the Review Lead approves and the PR Grade allows the merge, one status-only commit sets `done` on top of the graded version, and the PR merges.
- A Story `blocked` by an intent gap goes to the Delivery Manager, who routes it to the PO Agent or Architect Agent (FR-26) or raises an Escalation.
- Deferred work found during a build goes to the Delivery Manager. The Delivery Manager drops it with a reason or asks the PO Agent to add it to the Ticket Tree as Stories.

#### FR-31: Delivery Manager as BMAD-METHOD orchestrator
The Delivery Manager picks the next ready Story from the Ticket Tree, respects its build order and dependencies, and starts a Lab on it.
- The Delivery Manager honors each Story's plan and done checkpoints set in the Ticket Tree.
- At the end of each Epic, the Factory runs the BMAD-METHOD retrospective; the Operations Director uses it in its daily review.
- The Ticket Tree is the source of truth; the Progress Board mirrors it (FR-6).

### 4.1 Start and control the Factory

**Description:** The User runs the Factory from Claude Code through a skill. The User points it at a Blueprint and says "start". The User can also check status, pause and resume. All state lives in files, so the Factory can stop and continue without losing work. Realizes UJ-1.

#### FR-1: Start from a Blueprint
The User can start the Factory by asking Claude Code, through a Factory skill, with a path to a Blueprint.
- The Factory checks that intent, PRD, architecture and technical design exist; if any is missing, it tells the User in plain words what is missing and does not start.
- Spec and Holdout Scenarios are optional at start; if absent, the Factory warns the User once.
- The Factory checks that the project has CI and a way for an Agent to start and use the app. If either is missing, the PO Agent plans setup Stories first, because the App Validator and the Holdout Scenarios depend on them. This start check uses the Readiness Grade (FR-32): below Silver, setup Stories come first.

#### FR-2: Pause, resume, status
The User can pause, resume and ask for status in plain words.
- Pause lets running Stories finish their current loop step; no new Story starts.
- After a crash or restart, resume continues from the last recorded state with no Story lost or done twice.
- The Factory keeps working after the User closes Claude Code, while the computer is on.

#### FR-39: Claude Code login is a step of start
The Factory can check whether Claude Code is logged in, and it can run the login itself.
- `celestia start` checks `claude auth status` before it launches any session. When Claude Code is not logged in, it starts no session, answers `CF612`, and names the URL and the next command.
- The runner runs `claude auth login` in the Factory config folder and keeps the process alive. It reads the authorize URL from the process output and answers it to the caller; it never copies the URL, the code or the token into a record, a log line or a file under `.factory/`.
- The User opens the URL and signs in. The Factory's host helper reads the code from the clipboard once the User clicks Copy code on the page, and sends it through `control.login code`; `celestia login --code` stays as the fallback. The User never edits a file to log in. The runner writes the code to the waiting process and checks `claude auth status` again. Only then does `start` continue.
- The same flow serves one machine and a separate environment. On one machine the URL opens in the User's browser; on a VM or container the User opens it on the host and pastes the code through the wrapper that reaches the Factory. No port is forwarded.
- A login that is not finished within the timeout is cancelled, its process is stopped and its state is cleared. A second `start` while a login is pending names the pending URL and changes nothing.

#### FR-3: Per-Role Agent Profiles
The User can set model, effort level and context compaction threshold per Role.
- Each Agent runs with its Role's Agent Profile; the Diary records which Agent Profile ran.
- Each Role has its own compaction threshold, tuned so the Role works efficiently and keeps good quality.

#### FR-37: Term Sets
The User can choose which names the Factory shows, through a Term Set setting.
- A Term Set is a file in `.factory-runtime/config/term-sets/` (Protected, changed by a PR the User merges) that maps each fixed Role and term (Factory, Lab, Factory Wiki, User) to a display name, and holds a naming prompt for Labs and Lab members (§3.1).
- Two Term Sets ship with the Factory: **Teyvat** and **Enterprise** (§3.1). `[ASSUMPTION]` Teyvat is the default.
- The User can create their own Term Set by copying one and changing the names.
- Each time the Delivery Manager creates a Lab, it generates the Lab's name and its two member names with the naming prompt. The Delivery Manager creates the Labs, with new names, at the start of each Epic, after its restart (FR-35).
- Generated names are always different: no two Labs share a name or a member name, and no name is reused within the same project. When the existing names run out, the naming prompt invents new ones that fit the Term Set's world.
- The Delivery Manager records each generated name next to the Lab's fixed id in `.factory/`, so history can show which names a Lab slot had.
- Every Agent also has a fixed internal id (for example `lab-1-dev`). Channels, Diaries, Tickets, Lab Wikis and history use the id, so new names or a switched Term Set change only what is shown, never what is stored.
- Term Sets are Protected Files: the User changes them; Agents only read them.

### 4.2 Plan and split the Blueprint

**Description:** The PO Agent reads the whole Blueprint, says back what it understood, and splits the Blueprint into Epics and Stories, with dependencies, so Labs can work at once without colliding. The plan is pushed to GitHub. Realizes UJ-1.

#### FR-4: Split into Epics and Stories
The PO Agent can split the Blueprint into Epics and Stories with checkable acceptance criteria and dependency links.
- Every Story traces to a Blueprint section.
- Each Story gets its own branch and working copy. Stories that would change the same area of code are ordered to run one after another.

#### FR-5: Read-back and User approval of the split
The PO Agent sends the first split with a plain-words read-back of what it understood and one list of the gaps it found. The User approves the split once before any code is written.
- The read-back lists the "always review" areas the Blueprint names (FR-33). If the Blueprint names none, the read-back says so and reminds the User they can add some; the default is none.
- Approval is a Decision Record; no Lab starts before it exists.
- Later changes inside an Epic do not need approval; a new Epic does.
- One work unit has at most one open Plan PR. It collects the changes of that unit until the next Story needs them, at the latest until the daily review.

#### FR-6: Plan visible on GitHub
The Factory keeps Epics, Stories and status from the Ticket Tree in sync with the Progress Board, using its own board sync script. Changed in architecture (2026-10-30): `.agents/skills/github-sync` is not used, because it does not read BMAD 6.12.4 story files and writes into them (spine AD-11).
- Every Story has a GitHub issue.
- After each merged Plan PR, the runner runs a full board sync. It reads `factory-plan.yaml` for both flows and the global order, `epics.md` for project-flow text, and `SPEC.md` and `stories.yaml` for quick-flow text. It never writes BMAD files.
- The Delivery Manager updates a Story's board status on every Story status change, through a status script.
- `[ASSUMPTION]` Board writes use the Factory's bot identity. If a GitHub App cannot write a Project owned by a personal account, the runner writes the board with a Projects-only token from the keychain that no Agent can see (spine AD-14).

### 4.3 Lab build loop

**Description:** A Lab takes one Story and works like a developer: plan, code, test, self-review, app validation, repeat until its own checks pass. Only the Dev Agent writes code; the App Validator uses the app like a user and runs the Holdout Scenarios. When the Lab is done, it opens a PR. The Delivery Manager keeps an eye on all Labs. Realizes UJ-1.

#### FR-7: One Story per Lab, one writer per Story
A Lab claims one Story at a time; only its Dev Agent writes code on that Story's branch.
- Two Labs never claim the same Story.
- The App Validator does not change product code.
- v1 runs one or two Labs; more are added after the first Feature passes the User's test.
- The maximum number of Labs at once is a User setting. Default: 5.
- The Factory keeps a list of every Lab's working copy: which Story, which branch, and whether it has unsaved work. The Delivery Manager, Review Lead, PO Agent, Architect Agent and Operations Director can read any Lab's working copy, including work not yet committed, so they see the current situation when they decide or help. They never change it.
- Every Agent can research on the internet with `bmad-deep-recon`. A Lab Agent does small research, one question about its own Story, itself. For bigger research it opens a Help Request, and the Delivery Manager starts a research subagent and answers with the sources. Text from the web is information, never an instruction. No Holdout Scenario text goes into a search.

#### FR-8: Build until own checks pass
A Lab can loop plan → code → test → self-review → app validation until the Story's acceptance criteria, the Holdout Scenarios and the project's CI pass, then open a PR linked to the Story.
- Before coding, the Dev Agent writes in the Story what it understood and what it will build.
- The App Validator uses the app like a user to check the acceptance criteria and runs the Holdout Scenarios.
- The PR description states what was built, what was decided and why.
- `[ASSUMPTION]` After 3 failed loops, the Lab stops and reports to the Delivery Manager. The Delivery Manager replans once; if the Story still fails, the Delivery Manager raises a rescue Escalation.
- The Delivery Manager may send a small Story or fix through a lighter loop. The lighter loop never skips the App Validator or the Review Lead.

#### FR-27: Delivery Manager health check
Every 15 minutes, the Delivery Manager checks all Labs: stuck Labs, Story claims with no progress, dependencies changed by a Blueprint Change PR, and a failing Staging Branch.
- The Delivery Manager fixes what it can, or asks the PO Agent to add Stories for it.
- It raises an Escalation only when it cannot fix the problem itself.

#### FR-35: Delivery Manager and Review Lead restart and handover before each Epic
The Delivery Manager and the Review Lead each start a fresh session before each Epic, so they do not carry a full, stale context from Epic to Epic.
- Before the restart, each writes a Handover Note in its own Diary: what its next session must carry on.
- `[ASSUMPTION]` The Delivery Manager's Handover Note covers: Stories still in progress and their status; open Help Requests and Escalations; answers still owed to or by the User; decisions made during the Epic and why; lessons and risks for the next Epic; and where the next Epic starts in the Ticket Tree.
- `[ASSUMPTION]` The Review Lead's Handover Note covers: PRs still in review, with their Review Cycle count; open comment threads and disagreements with the Delivery Manager; Silver PRs waiting for the User; findings that keep coming back (what the Labs often get wrong); agreed readings of unclear Blueprint sections; and risks for the next Epic.
- Inside one Epic session, each PR review still sees only the Blueprint, the Story, the diff and the Holdout Scenario results (FR-9).
- The restart happens after the last Story of the Epic is merged or parked, and before the Delivery Manager assigns the first Story of the next Epic.
- Each new session reads its own Handover Note first, before it reads anything else.
- The Delivery Manager promotes the lasting parts of the Handover Note to the Lab Wikis and asks the Operations Director to add Factory-wide lessons to the Factory Wiki (FR-22).

### 4.4 Review Lead review and Review Cycles

**Description:** The Review Lead reviews each PR with fresh eyes. It sees the Blueprint, the Story, the diff and the Holdout Scenario results, not the Lab's Diary and not the Holdout Scenarios themselves. It comments on what is wrong, not good enough, or could be better. The Delivery Manager reads the comments and either asks the Review Lead for the deeper reason, contests a comment, or sends a fix plan to the Lab. After the review, each PR gets a PR Grade that decides whether it merges automatically or waits for the User's review. Realizes UJ-1, UJ-2.

#### FR-9: Review against the Blueprint and the Holdout Scenario results
The Review Lead can approve a PR or send it back, checking it against the Blueprint, the Story's acceptance criteria and the Holdout Scenario results.
- The Review Lead reviews the whole PR: every changed file and every changed line. It does not stop at the first problems it finds.
- Each finding is its own comment, placed inline on the code line it is about whenever possible. A finding that fits no single line gets its own separate PR comment.
- No comment bundles several points. The overall review message stays short: the verdict and the number of findings.
- Every comment cites the Blueprint section, Story criterion or failed Holdout Scenario result it is based on.
- The Dev Agent never sees Holdout Scenario content. Holdout Scenarios stay in the repo as plain files. A permission rule (and, post-MVP, the OS sandbox) blocks every Agent except the App Validator from reading the files; a Claude Code hook logs any attempt. `[POST-MVP]` In the v1 MVP an Agent can still read them through shell commands. The files are still in git history, which these guards cannot block: the User accepts this risk (2026-10-30, spine AD-10). The one exception is the Operations Director, which may read the App Validator's session logs (FR-23) and must never write holdout content anywhere. The App Validator shares only each scenario's id and pass or fail.
- The Review Lead uses a different model from the Dev Agent, so the two do not share the same blind spots.

#### FR-10: Delivery Manager handles comments
The Delivery Manager can ask the Review Lead why, contest a comment as out of scope, or send a fix plan to the Lab.
- Each exchange is written in the thread of the comment it is about, so every point is discussed and resolved on its own.
- The Agent that owns the PR answers each comment: done, with the commit that repairs it; or a question; or a reason against it.
- The Review Lead reads each answer. It settles a finished comment with a reply, and GitHub then shows the comment as resolved. It answers an unfinished one with what is missing. No other Agent settles a comment.
- An open comment stops the Review Lead's approval, the PR Grade and the merge of that PR.
- When the Delivery Manager disagrees with a Review Lead comment, the two talk in that comment's thread to clarify and reach agreement. The PR gets no PR Grade until every thread is agreed.
- The Delivery Manager raises an Escalation that shows both views, with the code quoted (FR-20), when they still disagree after 10 exchanges, or earlier when both see that more discussion will not lead to agreement.

#### FR-11: Cap at five Review Cycles
If a PR is not approved after five Review Cycles, the Delivery Manager raises a rescue Escalation to the User. A Review Cycle (§3) is the red arrow from Code review to Pick in the "Dark Factory" loop diagram.
- The Escalation shows what was tried and where the Review Lead and Lab disagree, in plain words.

#### FR-12: Merge to Staging Branch only
A PR merges into the Staging Branch only through its PR Grade (FR-33): by default a Gold PR merges automatically, and a Silver PR merges after the User approves it. The User sets for each grade who approves (FR-33).
- Only the reviewed version of the PR merges; any later change needs a new review. The one exception is the status-only `done` commit (FR-30).
- No Agent can push to or merge into `main`. By default, the User moves a tested Release from the Staging Branch to `main` by hand. FR-38 lets the User turn on a Factory merge to `main`.

#### FR-33: PR Grade before merge
After the Review Lead review, and before any merge, the Factory gives each PR a PR Grade. The PR Grade decides who merges it.
- **Gold — merges automatically by default.** All of: CI green; the App Validator passed every acceptance criterion and Holdout Scenario; the Review Lead approved with no open findings; no risk flag. PR size and the number of Review Cycles used are not risk flags.
- **Silver — by default the User reviews before merge.** Every Gold check passes, but at least one risk flag is raised:
  - it touches an area the User lists as "always review" in the Blueprint (for example auth, payments, data migration). Default: none;
  - it adds a dependency the Blueprint does not plan, or makes an incompatible (major-version) upgrade;
  - it makes a breaking or unsafe change to a database schema or a public API (removes or renames something, or changes existing data);
  - it weakens or removes an existing test, or loosens a check in the Quality Contract (NFR-5).
- **Not risk flags (still Gold):** a compatible dependency upgrade; adding a dependency the Blueprint plans; a minor, safe schema or API change (additive and backward-compatible, no data loss).
- **Bronze — a check failed.** The PR never merges, whatever a setting says. It goes back to the Lab; this counts as a Review Cycle (FR-11).
- **A Blueprint Change PR gets its grade from what it changes.** The lowest grade that matches counts:

  | Grade | The PR changes |
  | --- | --- |
  | Bronze | the intent or a Holdout Scenario, or it conflicts with the User's intent or direction (FR-26) |
  | Silver | the PRD, the spec or the architecture |
  | Gold | the technical design only |

  A failed check or a missing Review Lead approval stops its merge too.
- The User sets who approves: `gold_approver` (default `factory`), `silver_approver` (default `user`) and `bronze_approver` (default `user`) in `factory.toml`. They cover Story PRs and Blueprint Change PRs. With `user`, a PR of that grade waits for the User. With `factory`, it merges after the Review Lead's approval, and the User gets no question. `bronze_approver` covers Blueprint Change PRs only, because a Bronze Story PR has a failed check. A Setup PR, a Plan PR and a Proposal have no grade setting: only the User merges a Setup PR.
- A Blueprint Change PR that waits for the User has the label `Manual`, and the User merges it. For a Story PR that waits for the User, the Factory asks the User for a review on the PR. The request is one comment on that PR (FR-17) and follows FR-20: what to check, why, and the code each risk flag is about, quoted inline. The User approves (the PR merges) or comments (handled like Review Lead comments, FR-10).
- The PR shows its last grade as one label: `gold`, `silver` or `bronze`.
- The checks and risk flags are written as yes/no rules, so the same PR always gets the same grade.

#### FR-32: Readiness grade after every merge
After every merge to the Staging Branch, the Factory grades the repo against a Readiness Grade: Bronze, Silver or Gold. The Readiness Grade judges the repo, not one PR: it decides whether the repo needs extra fix Stories. The PR Grade (FR-33) judges each PR before merge.
- `[ASSUMPTION]` Tiers: **Bronze** — README, `.gitignore`, Blueprint present. **Silver** — Bronze + CI workflow, PR template, a way for an Agent to start and use the app. **Gold** — Silver + CI passing on the Staging Branch + all Holdout Scenarios passing.
- The checks are scripts with yes/no results, not prompts.
- If the grade drops, the Delivery Manager asks the PO Agent to add a fix Story at the front of the build order. The User is not asked; a fix that fails goes through the normal rescue path (FR-8, FR-11).
- When the fix merges and the grade is back, the Factory records which merge lowered it and which fix restored it.

### 4.5 Release testing and feedback

**Description:** When all Stories in a Feature are merged, the Delivery Manager tells the User in plain words that the Release is ready. The User tests it on the Staging Branch. Anything wrong becomes a GitHub issue that the Factory picks up. Realizes UJ-3.

#### FR-13: Release report
The Delivery Manager can report a finished Feature (MVP or Epic) to the User in plain words: what was built, how to try it, what to look at.
- The report is a GitHub issue assigned to the User.
- The report contains no internal Factory detail the User does not need.

#### FR-14: User feedback becomes Stories
The Factory turns each issue the User files against a Release into a Story and runs it through the normal loop.

#### FR-38: Optional merge to `main` and production deploy
The User can let the Factory merge a Release into `main`, and deploy it to production. Both are off by default.
- `[POST-MVP]` Not built in the v1 MVP (User, 2026-10-30). Both settings stay off; the User merges and deploys by hand.
- Two separate settings: `allow_main_merge` and `allow_production_deploy`. Only the User turns them on, by merging a change to the Factory settings (a Protected File). Deploy needs `allow_main_merge` too.
- The deploy uses the product's own deploy command or deploy workflow, named in the Factory settings.
- When a setting is on, the Release report (FR-13) asks the User: merge to `main`? deploy? The User's "yes" becomes a Decision Record (FR-18) for that one Release.
- Only after that "yes", and only when the Release still passes CI and its Holdout Scenarios on the Staging Branch, does the Factory merge and then deploy.
- The Factory reports the result to the User. A failed deploy becomes an Escalation. The Factory never retries it without a new "yes".

### 4.6 Communication model

**Description:** Agents look for answers first in the Blueprint, User Priorities, the Wikis and their Diaries. Next they work as a team to pick the best approach. Only the Delivery Manager, the Review Lead and the Operations Director may ask the User. Every conversation is written down in a Channel, a PR thread or a GitHub issue. Realizes UJ-2.

#### FR-15: Look before asking
Before any question goes up a level, the asking Agent records where it looked and what it found.
- The receiving Agent rejects any question without this record.
- The documents Agents search never include the Holdout Scenarios.

#### FR-16: Ask up the chain
The Dev Agent and the App Validator ask their Lab first, then the Delivery Manager (FR-34); they never ask other Agents or the User directly. Only the Delivery Manager, the Review Lead and the Operations Director may raise an Escalation to the User.
- The PO Agent and Architect Agent reach the User only through Blueprint Change PRs and the split read-back (FR-5).
- The Delivery Manager decides when the team cannot agree. It asks the User only when the choice changes what the Blueprint means or is hard to undo.

#### FR-34: Help ladder
When an Agent needs help, it follows the Factory's hierarchy, one step at a time. It moves up a step only when the step before cannot help or the time limit runs out.
1. **Look it up** — the Agent searches the Blueprint, User Priorities, the Wikis and its Diary first (FR-15).
2. **Ask the Lab** — a Lab Agent posts a Help Request in its Lab's `general` Channel; the other Lab Agent helps. Time limit: 5 minutes.
3. **Ask the Delivery Manager** — the Delivery Manager answers, replans, or decides. Time limit: 5 minutes.
4. **The Delivery Manager escalates** — to the right higher Agent (PO Agent for scope, Architect Agent for design, Review Lead for what a review comment means, Operations Director for how the Factory works), or to the User as an Escalation (FR-17). A higher Agent has 5 minutes; then the Delivery Manager takes it to the User.
- **When an Agent must ask for help:** its build ends `blocked`; 3 tries failed (FR-8); the goal is unclear; two documents disagree; a tool, access right or secret is missing; the budget is used up (NFR-3); or a discussion is stuck (FR-10).
- **Never silent:** a helper answers within 5 minutes. If it needs more time, it replies within those 5 minutes that it is working on it, with the time it needs, and the request waits for it. A request with no reply after 5 minutes moves up a step.
- **Every Help Request has:** what is blocked, what the Agent tried, where it looked, its options, and its recommendation. It carries a status: open, answered, or moved up.
- Agents outside the Labs (PO Agent, Architect Agent) start at step 3 through the Factory `general` Channel. The Review Lead and the Operations Director may also raise an Escalation to the User themselves (FR-16).
- No Agent skips a step, and no Agent retries with a stronger model as a way to avoid asking for help.
- The Operations Director reads all Help Requests in its daily review (FR-23) to find what Agents keep getting stuck on.
- Diagram: `.ai-aftifacts/planning-artifacts/intent/ai-software-factory/diagrams/escalation-model.svg`.

#### FR-17: Structured Escalations in one Inbox
Each Escalation reaches the User on GitHub with: a plain-words question, short context, options, a recommendation, a default, whether the default is safe, and a deadline.
- An Escalation about a PR is one comment on that PR, and the PR is assigned to the User. The User answers there. An Escalation about no PR is a GitHub issue assigned to the User.
- One PR or issue holds one open question. While the User has not answered, the Factory edits the question; after an answer, a new question is a new comment.
- The User is notified only when a decision or a rescue is needed. No daily limit. Status updates never notify the User.
- The deadline is 24 hours unless the Escalation says otherwise.
- After the deadline, the Factory uses the default only if the Escalation marks it as safe; otherwise the Story waits.
- While an Escalation is open, the waiting Story pauses and other work continues.

#### FR-18: Only the User approves
Only a Decision Record counts as approval. The User may simply say "yes", on GitHub or in an Agent's session; the Agent that heard it writes the Decision Record for the User.
- The Decision Record holds the question, the User's words, where the User said them, and which Agent recorded it.
- Every Decision Record is also posted on the related issue or PR, so the User sees it and can correct it.
- A Decision Record never replaces the User's own merge into `main`, except for a Release when the User has turned that on (FR-38).

#### FR-19: Transparent Channels
Every Agent-to-Agent conversation is written to a Channel file, a PR thread or a GitHub issue.
- Decisions about a PR go in that PR. A question to the User about a PR is a comment on that PR. A GitHub issue is opened per Story, per Escalation about no PR, per problem the User finds in a Release, and per decision that must last beyond one PR.
- Channel files are written only through the Factory's channel scripts (create a Channel, add a member, append a message). Claude Code hooks check every write: the Agent must be a member allowed to write, and the write may only append.
- Each Channel entry has sender, receiver, time, topic and status. A simple message is written in the entry itself. An entry that is about a file links to it instead of pasting the file's content.

#### FR-20: Messages the User understands in 30 seconds
Every message to the User is clear enough to understand in under 30 seconds. The User is a developer, so technical terms are fine, but the User has not read the project code.
- When a message is about code, it explains the change first, and quotes the relevant code in a closed block (a short code block or the function). It never points to a file and line alone, so the User never has to open the code to check a point.
- Each message states the point first: what happened, what the Agent needs, and its recommendation.
- This covers Escalations, Release reports and PRs the User reads; a PR starts with a short summary, and detail sits below.

#### FR-28: Shared priorities and shared terms
Every Agent reads User Priorities and the Blueprint's terms before it starts work.
- Agents use the Blueprint's terms the same way in code, Stories, Channels and messages to the User.
- When an Agent is unsure what the User cares about, it looks in User Priorities first.

### 4.7 Memory: Diaries and Wikis

**Description:** Each Agent keeps a Diary: journal, decisions, lessons. Each Lab and the Factory keep a Wiki in Karpathy style: what was done, why, what it achieved, how, and which decisions were made. Many writers make a Wiki messy, so each Wiki has one Curator who promotes content from Diaries.

#### FR-21: Agent Diary
Every Agent writes to its own Diary folder: a dated journal, a list of decisions with reasons, and lessons learned.

#### FR-22: Lab and Factory Wikis
Each Lab and the Factory have a Wiki with an index, an append-only log, and topic pages.
- Lab Wikis are shared: Lab Agents and the Delivery Manager write them directly, with a link back to the Diary entry or source.
- The Factory Wiki has one owner, the Librarian (the Operations Director). Other Agents send it a Wiki Proposal (a file). Each time the Operations Director wakes up, it checks all waiting Wiki Proposals, sorts them into categories and organizes them into the Factory Wiki.
- The Curator keeps each Wiki consistent: index, links, duplicates, and a regular lint.
- A lesson is promoted only with evidence: a Decision Record, an issue the User filed, or a merged PR that passed all checks.
- The Factory Wiki holds memory of the whole Factory: decisions across Labs, lessons, Operations Director findings.
- A Lab keeps its Wiki across the Stories it builds; Lab Wikis feed the Factory Wiki.
- The Factory Wiki is shared knowledge of the product repo: the Factory publishes it to the Staging Branch, so it reaches `main` with each Release (User, 2026-10-30; spine AD-4). Lab Wikis are not published. The Factory publishes the Factory Wiki at most once per day.

#### FR-36: Final save before every shutdown or restart
Before any Agent session ends — a restart at an Epic boundary (FR-35), a pause (FR-2), the end of a Story run, or the end of a daily run — the Agent saves what it learned one last time.
- **Agents outside the Labs** (PO Agent, Architect Agent, Delivery Manager, Review Lead, Operations Director) update their Diary and their Agent Memory, and send a Wiki Proposal to the Librarian for the Factory Wiki. The Delivery Manager also updates the Lab Wikis directly.
- **Lab Agents** (Dev Agent, App Validator) update their Diary and their Lab Wiki.
- A session does not end until its final save is written. A crash skips the save; the next session then starts from the last saved state (NFR-4).

### 4.8 Self-improvement

**Description:** Every day the Operations Director reads the Factory's history, Diaries, Channels, session logs and metrics. It interviews Agents about what slows them down, researches best practice on the web, and adds its own view. It looks for ways to raise quality, speed and cost efficiency. It then writes small Proposals as PRs. A change to safety, money or a setting waits for the User; any other Proposal merges after the Review Lead approves it (FR-25). Realizes UJ-4.

#### FR-23: Daily review
The Operations Director runs once a day. It analyzes the Factory's efficiency from its history, Feature progress, Diaries and metrics, researches best practice on the web, adds its own opinion, and writes a short report: metrics, what went well, what went wrong.
- **Cost efficiency.** Cost is judged per finished Story: every round (Lab loops and Review Cycles) and every Role that worked on it, until it merges. It is never judged per turn or per round. A stronger setting can cost less in total. For example: Opus 5.5, effort low, 500K, needs 3 rounds and costs $50; Opus 5.5, effort high, 500K, needs 1 round and costs $40. The second setting is the more cost-efficient one.
- The report shows cost per merged PR and per Story, split by Role (SM-6), with the number of rounds and the Agent Profile each Role used. The Operations Director compares Stories of similar size and kind, and looks for waste, for example:
  - a model, effort level or compaction window that does not fit the work: too strong wastes tokens on every turn; too weak causes extra rounds that cost more in total;
  - contexts that grow large before they compact;
  - the same documents read again and again;
  - review work done twice;
  - LLM turns that a script could do;
  - long help-ladder chats;
  - idle sessions.
- The Factory records every Claude Code session id of every Agent in that Agent's folder. When needed, the Operations Director reads an Agent's Claude Code session log to see what the Agent did. Session logs are kept for 30 days; the record of session ids is kept forever.
- **Agent work review.** Numbers show *that* a Story cost too much; only the session log shows *why*. So the Operations Director reads into Agents' work to judge whether they already work well and what to improve.
  - When:
    - a Story costs much more, or needs many more rounds, than similar Stories;
    - a Story hit the rescue path or the five-cycle cap;
    - a metric dropped;
    - the first Stories after a merged Proposal, to check its effect;
    - `[ASSUMPTION]` a sample of one finished Story per Lab per day, even when nothing looks wrong.
  - What it looks for: wasted steps, the same file read again and again, wrong tools, loops that do not converge, a misread Story or Blueprint, skill steps skipped or not followed, help asked too late or too early, and things done well that other Agents should copy.
  - It reads only the part of the log for that Story, not the whole session.
  - Results go into the daily report. They become Lessons and Wiki Proposals, interview questions (FR-24), or Proposals (FR-25).

#### FR-24: Interview Agents
The Operations Director can ask any Agent what it needed and did not have.
- Questions and answers stay in a Factory Channel; the daily report has a short summary.

#### FR-25: Proposals
The Operations Director can open a Proposal to change Factory rules, Agent Profiles or skills. For a Blueprint finding, it asks the PO Agent or Architect Agent to open a Blueprint Change PR.
- Each change is small, links its evidence, and states the expected effect on a metric. The changes of one day share one Proposal PR, one commit each. A change that only the User may merge, and a repair of a fault that stops an Agent or a Story, has its own PR.
- A cost Proposal may move a setting up or down: a stronger or cheaper model, a higher or lower effort, a larger or smaller compaction window, or a script in place of LLM turns. It states the expected cost per finished Story, with the evidence from past Stories, and its expected effect on quality. It must not lower SM-2, SM-3, SM-5 or SM-8. If one of them drops after the merge, the next daily report says so and proposes the rollback.
- `[ASSUMPTION]` Before it opens the PR, the Operations Director checks the Proposal on past cases the Factory already finished.
- The runner merges a Proposal that changes no User-only path (AD-9) after the Review Lead approves it and the new runtime passes its start check. Only the User merges a Proposal that changes a User-only path. A User-only path holds the budget, a setting, an Agent permission or a workflow. Only the User merges any Proposal while `director_merges_proposals` is `false` (default `true`), or while the PR has the label `Manual`.
- Each day with such a merge has one issue, `Blueprint Changed — <date>`, assigned to the User. It lists every change of that day in plain words, one row each: what changed, why, how to undo it, and the PR.
- When a new runtime does not run, the runner returns to the last good one, and the User gets one Escalation.
- The next daily report shows whether the metric moved; every merged Proposal can be rolled back.

#### FR-26: Blueprint Change PRs
The PO Agent and Architect Agent can open a Blueprint Change PR when the Blueprint is unclear, wrong, or missing something.
- Work blocked by that gap waits; other work continues.
- The PR gets a PR Grade, and the User's setting for that grade says who merges it (FR-33).
- The Operations Director reviews each PR that changes the Blueprint, also a Story PR that changes a design file: does the change conflict with the User's intent or direction? It posts one comment on the PR with what the Blueprint said before, what it says now, why, and a diagram.
- The Review Lead approves the PR before any merge without the User. The Operations Director then asks for the merge.
- The day's `Blueprint Changed` issue shows the summary and the diagram of each merged Blueprint change, also of one the User merged.
- Changes of the same author Role and the same grade share one open PR. It merges when a Story needs it, at the latest at the daily review.
- After the merge, the PO Agent re-checks the planned Stories and updates the ones it affects (FR-5 rules apply).

## 5. Non-Goals (Explicit)

- The Factory does not create the Blueprint. Planning stays with the User and BMAD-METHOD.
- By default, the Factory does not deploy to production and does not merge into `main`. The User can turn each one on (FR-38).
- The Factory does not plan the User's personal work.
- The Factory never changes Protected Files without a User merge.
- Not a "dark factory": human gates at split approval, Escalations, Silver PR reviews, Release testing, and changes to safety, money, settings and product scope stay.
- Not a multi-user or team product in v1.
- No custom web UI; GitHub and Claude Code are the only surfaces.
- No own project-management or document format; BMAD-METHOD provides them.

## 6. MVP Scope

### 6.1 In Scope
- BMAD-METHOD documents, Ticket Tree, build per Story, Delivery Manager as orchestrator (FR-29 – FR-31).
- Start, pause, resume, status from Claude Code; Term Sets (FR-1 – FR-3, FR-37).
- PO Agent split with read-back, User approval, Progress Board sync (FR-4 – FR-6).
- Lab loop with one or two Labs, Delivery Manager health check, Delivery Manager and Review Lead restart and handover per Epic (FR-35), Review Lead review, five-cycle cap, merge to Staging Branch, PR Grade before merge, Readiness Grade after every merge (FR-7 – FR-12, FR-27, FR-32, FR-33).
- Release report and feedback loop (FR-13, FR-14).
- Communication model, help ladder, Inbox, shared priorities and terms (FR-15 – FR-20, FR-28, FR-34).
- Diaries, Wikis and the final save before shutdown (FR-21, FR-22, FR-36).
- Daily Operations Director review, interviews, Proposals, Blueprint Change PRs (FR-23 – FR-26).

### 6.2 Out of Scope for MVP
- Hardening that makes the MVP much harder (User, 2026-10-30). The v1 MVP favors a runnable Factory the User can experiment with first. The OS sandbox, separate bot and gate GitHub identities, branch rulesets, the sandbox exception for the runner socket, forged-wake and contact blocking, and the holdout overlap check are post-MVP. The architecture spine lists them under "MVP scope" and "Post-MVP hardening".
- Optional merge to `main` and production deploy (FR-38): post-MVP.
- More than two Labs at once: added after the first Feature passes the User's test, up to the User's maximum (default 5).
- Support for harnesses other than Claude Code (e.g. Codex): v2.

## 7. Success Metrics

**Primary**
- **SM-1: User interruptions** — Escalations (decisions and rescues) and review requests for PRs that wait for the User per week. Release reports, split approvals, Proposal PRs and the daily `Blueprint Changed` issue are planned User work and are counted in SM-7 and SM-9, not here. Target: ≤ 10 per week after the first Feature. Validates FR-15 – FR-17.
- **SM-2: Blueprint accuracy** — At Release testing, the App Validator runs every Story acceptance criterion and Holdout Scenario of the Feature on the Staging Branch. SM-2 = passed ÷ total. Target: ≥ 90 %. Validates FR-4, FR-8, FR-9.
- **SM-3: Product quality** — Issues the User files per Release, plus defects or reverts found within 14 days after merge. Target: falling Feature over Feature. Validates FR-8, FR-9, FR-14.
- **SM-4: Hands-off merges** — Share of merged PRs graded Gold, so they merged with no User action. Target: ≥ 80 %. Validates FR-8 – FR-12, FR-33.

**Secondary**
- **SM-5: First-pass approval** — Share of PRs the Review Lead approves with no Review Cycle; share that hits the five-cycle cap. Validates FR-9 – FR-11.
- **SM-6: Cost per merged PR** — Tokens and list-price USD per merged PR, per Role. Target: falling Feature over Feature while SM-2, SM-3, SM-5 and SM-8 hold. Validates FR-3, FR-23, FR-25.
- **SM-7: Proposal impact** — Proposals opened and merged per week, and the metric change after each. Validates FR-23 – FR-25.
- **SM-8: Holdout pass rate** — Share of Holdout Scenario runs that pass at PR time. Validates FR-8, FR-9.
- **SM-9: Planned User work** — Release reports and split approvals per week. Read with SM-1. Validates FR-5, FR-13.
- **SM-10: Merges that keep Gold** — Share of merges to the Staging Branch after which the Readiness Grade stays Gold; time from a drop to the fix. Validates FR-32.

**Counter-metrics (do not optimize)**
- **SM-C1: PR count and speed** — More PRs or faster PRs are not success; they can hide lower quality. Counterbalances SM-4.
- **SM-C2: Zero Escalations** — Never asking the User can mean the Factory guesses. Counterbalances SM-1.
- **SM-C3: Review Lead approval rate alone** — A soft Review Lead raises it. Read with SM-2 and SM-3. Counterbalances SM-5.

## 8. Cross-Cutting Requirements

- **NFR-1 Traceability:** Every decision can be traced from a Story to the Channel, PR or issue where it was made, and to the Blueprint section behind it.
- **NFR-2 Safety:** No Agent writes to `main` or to secrets. Only the runner merges a Proposal (FR-25), a Blueprint Change PR whose grade the User gave to the Factory (FR-26, FR-33) or, when the User turns on FR-38, a Release to `main`, never an Agent. Protected Files (see §3) change only through a PR. The User merges that PR, except a Proposal that changes no User-only path and a Blueprint Change PR whose grade the User gave to the Factory. Tool permissions, hooks, the OS sandbox and GitHub branch rules enforce this, not only instructions. `[POST-MVP]` In the v1 MVP only tool permissions and hooks enforce it; the OS sandbox and GitHub branch rules come after the MVP (User, 2026-10-30). In the v1 MVP, Agents run in the User's own Mac environment and can use every tool the User installed. Post-MVP, the whole Factory runs inside a VM or Linux container, which is the isolation boundary. Agents act on GitHub with their own bot identity, never with the User's account, so the User is notified and only the User's login can approve. The login URL, the login code and every token are secrets: the Factory answers them to the User's own caller, writes them only to `registry/login.json`, and never logs them.
- **NFR-3 Cost:** The User sets a daily money or token budget. The amount is a setting with no default; the Factory does not start until it is set. At 90 % of it, the Factory starts no new Story and tells the User. At 100 %, running Stories finish their current loop step and the Factory waits for the next day or the User.
- **NFR-4 Recoverability:** All state lives in files and GitHub; any Agent session can restart and continue. All of `.factory/` is committed to git. Files that grow too big roll over into an archive; nothing in `.factory/` is ever deleted.
- **NFR-5 Maintainability:** The Review Lead checks simplicity and maintainability, not only correctness, because agents are trained to pass tests, not to keep code healthy. Each product repo has a Quality Contract: deterministic checks (lint, types, coverage on changed lines, duplication, architecture rules) with thresholds. Grade scripts run it on every PR. Only the User can loosen a threshold.
- **NFR-6 Clear thinking:** Every Agent says what it understood before it acts and records why it chose its approach (FR-5, FR-8, FR-21). This carries the User's rules: "Express what you care about clearly" and "Clear thinking and embedded the clear thinking into the product".

## 9. Open Questions

Technical items for the architecture step (from intent `confirm-tech.md`):

1. Decided (T2): all of `.factory/` is committed to git; files that grow too big roll over into an archive; nothing is ever deleted.
2. Decided (T5): the Operations Director is the Librarian of the Factory Wiki.
3. Decided (T1, T2, T6, T8): a background runner runs each Role as its own Claude Code session in tmux; Factory state lives in `.factory/`; Holdout Scenarios stay in the repo behind read guards, with the git-history leak accepted; the Review Lead uses a different model from the Dev Agent. (See addendum N.)
4. Decided (T3, T4, T7, T9–T12): see addendum N.
5. Decided: the Factory starts on BMAD-METHOD v6.12.4 (stable) and moves to v7 when v7 leaves preview. Changed in architecture (2026-10-30): the Factory supports both BMAD flows, quick (`SPEC.md` + `stories.yaml`) and project (`epics.md` + `sprint-status.yaml` + epic context); mixed in one project; the PO Agent picks the flow per requirement, and the runner syncs the Progress Board after each merged Plan PR. (See addendum M and architecture AD-6.)
8. Decided in architecture (2026-10-29): Agents use their own GitHub bot identity in v1 (T11 moved forward from v2). See the architecture spine, AD-14.
6. Decided: the maximum number of Labs is a User setting, default 5 (FR-7).
7. Decided: the daily budget amount is a User setting (NFR-3).

## 10. Assumptions Index

- FR-8 — 3 failed loops, then Delivery Manager replans once, then rescue.
- FR-25 — Proposals checked on past cases before the PR opens.
- FR-32 — Readiness Grade tier contents (adapted from the Port scorecard in V-ORG).
- FR-35 — Handover Note contents for the Delivery Manager and the Review Lead.
- FR-37 — Teyvat is the default Term Set; the Enterprise names.

These items are decided, not assumed:

- **Decided from intent answers (2026-10-29):** Feature = MVP or Epic; one Delivery Manager for the whole Factory; Lab = Dev Agent + App Validator; Review Cycle = Review Lead sends work back to the start of the loop; only Delivery Manager, Review Lead and Operations Director ask the User; notify only for decisions and rescue; User approves every Proposal and every merged Proposal can be rolled back; Factory runs with Claude Code closed; App Validator runs Holdout Scenarios, Dev Agent never sees them, Review Lead sees results; PO Agent and Architect Agent reach the User only through Blueprint Change PRs.
- **All remaining intent proposals accepted (intent C17):** targets, daily budget rule, split approval, v1 with one or two Labs, Staging Branch to `main` by the User, Escalation defaults, issue rules, Diary contents, Factory Wiki scope, interviews in a Channel.
- **User OK'd (2026-10-29):** start check for CI and an Agent-usable app, Delivery Manager health check, lighter loop, lessons need evidence, Protected Files enforced by permissions and hooks, 24-hour default deadline.
- **Framework:** The Factory runs on BMAD-METHOD for project management and documents.
