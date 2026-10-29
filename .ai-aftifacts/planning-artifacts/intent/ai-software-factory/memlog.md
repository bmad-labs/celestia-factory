# AI Software Factory — Reading Log

Log of sources read for [intent.md](intent.md). Each file read in full. This is the only file that keeps history.

## Sources read

Main sources are IDEA and CHAT. The other rows are background: they give proposals (tag **P**), never rules.

| # | Source | Summary | Feature | Notes |
| --- | --- | --- | --- | --- |
| 1 | IDEA | User's factory idea, verbatim copy in [sources/factory-idea.md](sources/factory-idea.md) | F1–F9 | Main source. Read in full. Traps: term "feature" used for epic and for cycle; Factory wiki text says "memory of the lab" (copy slip?); roles "PO" and "validator" named but not defined; two different lab loop orders. |
| 2 | CHAT | User answers A1–A17, verbatim in [sources/user-answers.md](sources/user-answers.md) | F1–F9 | Main source. Gives decisions C1–C15. Two guesses not answered (where it runs; one story per lab). |
| 3 | V-FOCUS | `_input/videos/AI Makes Us WAY Faster but Fries Our Focus/summary.md` | Background | The problem: switching, waiting, watching. Fix = autonomy, batched decisions. User says the pain is "a lot like" this (C2). |
| 4 | V-HARNESS | `_input/videos/Let Your AI Agent Do ITS OWN Harness Engineering/summary.md` + frames `cue_0000`, `cue_0001` | Background | Agent learns only from fixes a person confirmed; proposed changes need human Apply; versioned, can roll back. |
| 5 | V-DARK | `_input/videos/My AI Dark Factory Dream Is Dead/summary.md` + frames `cue_0004`, `cue_0006`, `cue_0015`, `cue_0017`, `cue_0018` | Background | Plan → split → loop → staging → production. Hard rules: 3 tries then ask; 2 send-backs max; protected files; holdouts hidden from builder; manager agent every few hours. |
| 6 | V-ORG | `_input/videos/Run Your AI Software Factory Like a Real Engineering Org/summary.md` + frames `cue_0001`, `cue_0005` | Background | Registry with owners, agent identity, readiness scorecard, context lake. Mostly beyond one user. |
| 7 | V-SKILL | `_input/videos/The Most Valuable Skill to Learn in the Age of AI/summary.md` | Background | Communication is the core skill; grill-me surfaces unknown unknowns; shared domain language; good environment raises the floor. |
| 8 | RESEARCH | `.ai-aftifacts/planning-artifacts/prds/prd-into-the-multiverse-asmoday-2026-10-29/research-landscape.md` (digest returned in chat) | Background | One writer per change; fresh-context reviewer with reply path; escalation as a structured record; relayed approval is not consent; one curator per wiki; small human-gated self-changes; Claude Code agent teams cannot nest. Some numbers unverified. |
| 9 | BMAD-DOCS | `https://docs.bmad-method.org/plan/choose-a-planning-path/`, `https://docs.bmad-method.org/build/build-a-change/`, Autonomous Development Loops page, screenshots in `_input/bmad-method/` | F2, F3, F9 | Main source for how the factory runs (C18). Planning paths, Sofia the PO and `tickets.toml`, `bmad-build` / `bmad-build-auto` flow and statuses, `bmad-loop` orchestrator contract. Installed `_bmad/` lacks the PO agent and ticket script. |

Not a source: the PRD draft `prd.md` (user choice, C15).

Adapted (30% rule): sources were already read in full earlier in this session, so the four core docs were written in one pass in source order instead of one update per source. Added a `sources/` folder because IDEA and CHAT exist only in chat.

## Clarifications from the user

| # | Clarification | Date | Docs changed |
| --- | --- | --- | --- |
| C1 | All five videos and nine named diagram frames count as inputs. No other documents. | 2026-10-29 | memlog.md |
| C2 | The user's pain today is "a lot like" V-FOCUS: many agent sessions, constant switching. | 2026-10-29 | intent.md, nfr.md |
| C3 | Goal: factory consumes the Blueprint and produces a product that matches it with high quality, "not like vibe coding". Asking the user sometimes for rescue is fine. The factory improves itself. | 2026-10-29 | intent.md, fr.md, nfr.md |
| C4 | One user: "Just me". | 2026-10-29 | intent.md |
| C5 | The factory starts from a skill: the user opens Claude Code and asks it to start the factory. | 2026-10-29 | fr.md |
| C6 | One Blueprint covers the whole project: intent, PRD, spec, architecture, technical design. | 2026-10-29 | intent.md, fr.md |
| C7 | The PO agent splits the Blueprint into epics and stories. | 2026-10-29 | fr.md |
| C8 | Supervisor approves a PR; the PR merges into a staging branch, not main. The user tests the whole release. Problems become new issues. | 2026-10-29 | intent.md, fr.md |
| C9 | The administrator runs every day. | 2026-10-29 | fr.md |
| C10 | PO and Architect agents change the Blueprint only by opening a PR for the user. | 2026-10-29 | fr.md, nfr.md |
| C11 | Holdout scenarios: yes. | 2026-10-29 | fr.md |
| C12 | User questions arrive as GitHub issues assigned to the user. `.agents/skills/github-sync` syncs epics, tickets and the progress board. Plan and progress must be visible on GitHub. | 2026-10-29 | fr.md |
| C13 | Measures: user interruptions, PRs merged without help, holdout pass rate, plus accuracy and quality of the product. | 2026-10-29 | nfr.md |
| C14 | The factory does not create the Blueprint, does not deploy to production, does not plan the user's work. | 2026-10-29 | intent.md |
| C15 | This intent set uses IDEA and CHAT as main sources, videos and research as background, and not the PRD draft. Folder: `.ai-aftifacts/planning-artifacts/intent/ai-software-factory/`. | 2026-10-29 | memlog.md |
| C16 | For Q10 the user sent a screenshot of the V-DARK "Part 2 — The loop" diagram (same as frame `cue_0015`) and pointed at the red arrow: Code review sends the work back to Pick, and the issue goes round the loop again. | 2026-10-29 | memlog.md, fr.md, confirm-po.md |
| C17 | User chose option 1, "accept all picks": every remaining proposal in confirm-po.md (Q2, Q3, Q5, Q8, Q9, Q11–Q14, Q16, Q18–Q23, Q25–Q27) becomes a decision. The Q27 budget amount stays a setting the user fills in. Plain [P] tags on ACs with no Q number stay proposals. | 2026-10-29 | all docs |
| C18 | The factory operates on the BMAD-METHOD framework for project management and documents (BMAD-DOCS). | 2026-10-29 | intent.md, fr.md, memlog.md |
| C19 | User asked for a diagram of the agent structure and the user. Added section "Agent structure" to intent.md. First as Mermaid; on user request replaced by an SVG file, diagrams/agent-structure.svg. | 2026-10-29 | intent.md |
| C20 | The user is a developer and can read code, but does not read the factory's code or the project code. Messages to the user must be clear in under 30 seconds. Never reference a file and line without quoting the code block or function inline, so the user never has to open the code. | 2026-10-29 | fr.md, nfr.md, intent.md; PRD FR-20 |
| C21 | The supervisor must review the whole PR and put comments inline on the code where possible. One point per comment; no long comment that bundles many points. | 2026-10-29 | fr.md; PRD FR-9, FR-10 |
| C22 | Readiness grade (Gold/Silver/Bronze, V-ORG): after every merge to staging, grade the repo; if it drops, the leader adds a fix story without asking the user (user chose option 1). In the video the grade sits on the repo and each merged PR triggers it. | 2026-10-29 | fr.md; PRD FR-32 |
| C23 | Two grades. Repo grade (after merge) decides if extra fix tickets are needed. PR grade (before merge) decides if a PR can auto-merge or needs human review. | 2026-10-29 | fr.md; PRD FR-32, FR-33 |
| C24 | PR grade tuning: compatible dependency upgrade = Gold; adding a dependency planned in the Blueprint = Gold; minor and safe schema or API change = Gold. Leader disagreeing with a supervisor comment is not a flag: they must talk to clarify and agree. | 2026-10-29 | fr.md; PRD FR-10, FR-33 |
| C25 | "Always review" areas: the user specifies them in the Blueprint; default none. Leader-supervisor disagreement goes to the user after 10 exchanges, or earlier when they cannot agree and more discussion has no point. | 2026-10-29 | fr.md; PRD FR-5, FR-10, FR-33 |
| C26 | "Maximum 5 cycle" = the rescue limit goes from 3 to 5 review cycles; the cycle count is not a PR grade flag. PR size is not a flag either (no size limit). | 2026-10-29 | fr.md, intent.md, confirm-po.md, diagrams/agent-structure.svg; PRD FR-11, FR-33 |
| C27 | Escalation model (help ladder): follow the hierarchy. An agent needing help asks in its lab's general channel first, then the factory leader; the leader escalates to higher agents or the user. Time limits: 30 minutes in the lab, 2 hours at the leader or a higher agent. No "retry with a stronger model" step. | 2026-10-29 | fr.md; PRD FR-16, FR-34 |
| C28 | Help ladder speed-up: every step has 5 minutes (was 30 minutes and 2 hours). A helper that needs more time must reply first and ask the requester to wait, never stay silent. PO and Architect agents start at the leader: OK. | 2026-10-29 | fr.md; PRD FR-34 |
| C29 | User asked for an escalation model diagram. Added diagrams/escalation-model.svg and section "Escalation model" in intent.md; linked from PRD FR-34. | 2026-10-29 | intent.md, diagrams/escalation-model.svg; PRD FR-34 |
| C30 | The leader restarts before each epic. Before the restart it writes a handover note in its diary: what the next session must carry on. | 2026-10-29 | fr.md; PRD FR-35 |
| C31 | The supervisor agent follows the same rule: it writes a handover note in its diary and restarts before each epic. | 2026-10-29 | fr.md, confirm-tech.md; PRD FR-35 |
| C32 | The leader's health check runs every 15 minutes (was every few hours). | 2026-10-29 | PRD FR-27 |
| C33 | Before any shutdown or restart, agents outside the labs update their diary, memory and wiki one last time; lab agents update their diary and the lab wiki. | 2026-10-29 | fr.md, confirm-tech.md; PRD FR-22, FR-36 |
| C34 | Tech lead answered T1–T12 in confirm-tech.md (tmux runner, `.factory/`, hook-guarded channel files with members and public/private, per-role compact threshold, shared lab wiki + librarian-owned factory wiki, holdouts in repo behind a read hook, T7–T12 as proposed). Open: T2 commit policy, T5 librarian identity. | 2026-10-29 | confirm-tech.md; PRD |
| C35 | T2: all of `.factory/` is committed; oversized files roll over to an archive; never delete. T5: the administrator is the librarian; at each wake-up it checks all wiki proposals, categorizes them and organizes them into the factory wiki. | 2026-10-29 | confirm-tech.md; PRD |
| C36 | The maximum number of labs is a user setting, default 5. The daily budget amount is a user setting. | 2026-10-29 | nfr.md; PRD FR-7, NFR-3 |
| C37 | Names from Genshin Impact: Administrator = Asmoday, Supervisor = Neuvillette, Leader = Domain Keeper, PO = Nahida, Architect = Zhongli, Dev = Albedo, App validator = Paimon, user = Traveler; labs = Domains named after Teyvat nations; factory wiki = Irminsul. Product and repo renamed to Celestia Factory / `celestia-factory`. | 2026-10-29 | intent.md, diagrams; PRD §3.1; README |
| C38 | Term settings: the user can choose and create term sets. Ship a professional Enterprise term set besides Teyvat. Each lab has a name, and lab members differ per lab. | 2026-10-29 | intent.md, fr.md; PRD §3.1, FR-37 |
| C39 | Lab names and member names are generated by the leader each time, so they differ. The term set includes the prompt used to generate them. | 2026-10-29 | intent.md, fr.md; PRD §3.1, FR-37 |
| C40 | Labs get new names at the start of each epic (after the leader restarts). Names are never reused in a project; when they run out, invent new characters and places based on the world setting. | 2026-10-29 | fr.md; PRD §3.1, FR-37 |

## Open questions

Items with status `Open` or `Confirm with PO` are in [confirm-po.md](confirm-po.md). Items with status `Confirm with tech lead` are in [confirm-tech.md](confirm-tech.md).

The user may answer inline: a line `=> <answer>` under a question row. Move each answer into the Answer column, then delete the `=>` line.

The user is both PO and tech lead.

| # | Question | Source | Answer | Status |
| --- | --- | --- | --- | --- |
| Q1 | C5 says the user starts the factory from Claude Code. IDEA says "the user never view the factory in detail". Must the factory keep working after the user closes Claude Code or the computer sleeps? Proposal: it keeps working while the computer is on, without an open chat window. Audience: PO. | IDEA (Communication model), CHAT A6 | "yes" (must run with Claude Code closed) | Answered |
| Q2 | C6 lists five Blueprint parts. No source says what happens when one is missing. Proposal: no start without intent, PRD, architecture and technical design; spec and holdout scenarios are optional with a warning. Audience: PO. | CHAT A7 | "1" — accept all picks (C17) | Answered |
| Q3 | No source says if the user checks the PO agent's split before building starts. V-DARK approves the split once. Proposal: user approves the first split once; changes inside an epic need no approval; a new epic does. Audience: PO. | CHAT A8, V-DARK | "1" — accept all picks (C17) | Answered |
| Q4 | IDEA uses "feature" three ways: "pull request of implemented feature", "finished epic or feature", "3 feature back and fix cycles". What is a feature? Proposal: feature = epic; one story = one PR; "3 feature back and fix cycles" means 3 review cycles on one PR. Audience: PO. | IDEA (Imagination, Communication model) | "feature is feature user request. it can be MVP, epic" | Answered |
| Q5 | No source says how many labs work at once. CHAT did not answer the guess "many labs at the same time". Proposal: start with 1–2 labs; add more after the first epic passes the user's test. Audience: PO. | CHAT (not answered) | "1" — accept all picks (C17) | Answered |
| Q6 | IDEA says "The leader agent of the lower layer … update/replan to the labs". One leader for the whole factory, one per epic, or one per lab? Proposal: one leader per epic; it runs all labs of that epic. Audience: PO. | IDEA (Imagination) | "1 leader for whole factory" | Answered |
| Q7 | IDEA lab channels "dev1->dev2, dev1 -> validator" mean a lab has two or more developers and a validator. IDEA also says labs work "until their story finished". Do two developers change the same story at once? Proposal: one developer writes code for one story; the validator tests; a second developer works on a different story (RESEARCH: two writers on one change break). Audience: PO. | IDEA (Lab design), RESEARCH | "dev agent, app validator" | Answered |
| Q8 | IDEA gives two lab loops: "planning -> coding -> review -> testing -> back to planning or coding" and "coding->test->self-review -> coding". Which order is right? Proposal: plan → code → test → self-review → back to plan or code; both describe the same loop. Audience: PO. | IDEA (Imagination) | "1" — accept all picks (C17) | Answered |
| Q9 | IDEA: supervisor reviews "against the user blueprint and plan". Which plan: the PO's story, or the lab's own working plan? Proposal: Blueprint + story acceptance criteria + holdout scenarios (C11); not the lab's working plan or diary. Audience: PO. | IDEA (Imagination) | "1" — accept all picks (C17) | Answered |
| Q10 | IDEA: "If the PR cannot merge during 3 feature back and fix cycles". What counts as one cycle? Does a leader question to the supervisor count? Proposal: one cycle = one supervisor review that does not approve, then one fix; questions do not count; limit is per PR. Audience: PO. | IDEA (Imagination) | "The red arrow here" + screenshot of V-DARK loop diagram (C16) | Answered |
| Q11 | IDEA: "notify to user for recure". What does the factory do while it waits? Proposal: that story waits; other stories continue; the user answers on the GitHub issue. Audience: PO. | IDEA (Imagination), CHAT A13 | "1" — accept all picks (C17) | Answered |
| Q12 | C11 says yes to holdout scenarios. No source says who writes them. Proposal: the user writes them as part of the Blueprint; the PO agent may draft, the user approves; labs never see them. Audience: PO. | CHAT A12 | "1" — accept all picks (C17) | Answered |
| Q13 | C8 merges to staging, not main. No source says who moves a tested release from staging to main. Proposal: the user does it by hand after the release test passes. Audience: PO. | CHAT A9, A15 | "1" — accept all picks (C17) | Answered |
| Q14 | IDEA: "Leader agent report the progress to user when it finished epic or feature". C12: progress board on GitHub. Where does the report go and what is in it? Proposal: one GitHub issue per finished epic, assigned to the user: what was built, how to try it on staging, what to check. Audience: PO. | IDEA (Communication model), CHAT A13 | "1" — accept all picks (C17) | Answered |
| Q15 | IDEA: "Only leader, PO or higher level can ask user". C10 adds an Architect agent. Which roles may ask the user? Proposal: PO, Architect, leader, supervisor, administrator; lab agents never. Audience: PO. | IDEA (Communication model), CHAT A11 | "leader, supervisor and higer agents" / "Yes" (PO and Architect agents reach the user only through Blueprint PRs) | Answered |
| Q16 | IDEA: ask the user only when "team cannot decided". Who says the team cannot decide? Proposal: the leader decides after the team talks; it asks the user only when the choice changes what the Blueprint means or is hard to undo. Audience: PO. | IDEA (Communication model) | "1" — accept all picks (C17) | Answered |
| Q17 | C12: one GitHub issue per question. C2: the pain is interruptions. How often may the factory notify the user? Proposal: questions wait in one batch; at most two notifications a day; only a safety problem may notify at once. Audience: PO. | CHAT A3, A13, V-FOCUS | "When need decision or need to recuse" | Answered |
| Q18 | No source says what happens when the user does not answer. Proposal: each question has a recommended default and a deadline; the factory uses the default after the deadline only when the question marks the default as safe; else the story waits. Audience: PO. | IDEA (Imagination), RESEARCH | "1" — accept all picks (C17) | Answered |
| Q19 | IDEA: "when talk with user, agents need to not use deep technical term". Does this cover PR text the user reads (Blueprint PRs, administrator proposals)? Proposal: every text for the user starts with a plain summary; technical detail sits below and is optional to read. Audience: PO. | IDEA (Communication model) | "1" — accept all picks (C17) | Answered |
| Q20 | IDEA: "Create github issue if needed". When is it needed? Proposal: one issue per story, per user question, per problem the user finds in a release, and per decision that must outlive one PR. Audience: PO. | IDEA (Communication model) | "1" — accept all picks (C17) | Answered |
| Q21 | IDEA: "a folder to story dairy, journal, decisions". Are diary and journal two things? Proposal: one folder per agent called the diary, with a dated journal, a decision list with reasons, and lessons learned. Audience: PO. | IDEA (Agent design) | "1" — accept all picks (C17) | Answered |
| Q22 | IDEA Factory design: the factory wiki stores "the shared memory of the lab" — same words as the lab wiki. Copy slip? Proposal: the factory wiki holds memory of the whole factory: decisions across labs, lessons, administrator findings. Audience: PO. | IDEA (Factory design) | "1" — accept all picks (C17) | Answered |
| Q23 | IDEA: the administrator creates "the proposal for update the factory or improve the blueprint". C10: "PO and architecture agent update blueprint by create PR". Who opens a Blueprint PR from an administrator finding? Proposal: the administrator sends the finding to the PO or Architect agent; they open the PR. The administrator opens factory-change PRs itself. Audience: PO. | IDEA (Imagination), CHAT A11 | "1" — accept all picks (C17) | Answered |
| Q24 | IDEA says the administrator creates a proposal, but not who approves it. Proposal: no change to factory rules, agent settings or skills applies until the user merges the PR; every change can be undone. Audience: PO. | IDEA (Imagination), V-HARNESS | "user" / "yes" (every merged change can be undone) | Answered |
| Q25 | IDEA: the administrator will "interview the other agents". What does the user see of it? Proposal: questions and answers stay in a factory channel; the daily report has a short summary. Audience: PO. | IDEA (Imagination) | "1" — accept all picks (C17) | Answered |
| Q26 | C13 adds "accuracy and quality of product" but gives no definition or target. Proposal: accuracy = share of acceptance criteria and holdout scenarios that pass in the release test, target 90% or more; quality = problems the user finds per release plus defects found within 14 days after merge, going down each epic; interruptions 10 or fewer a week; PRs merged without user help 80% or more. Audience: PO. | CHAT A14 | "1" — accept all picks (C17) | Answered |
| Q27 | IDEA asks the administrator to "analyze the efficiency of the factory". No source gives a money or token limit. Proposal: the user sets a daily budget; at 90% the factory starts no new story and tells the user. Audience: PO. | IDEA (Imagination), RESEARCH | "1" — accept all picks (C17) | Answered |

| Q28 | The Q10 diagram puts holdout scenarios in App validation ("uses the app like a user, runs the holdouts") and hides them from the builder. Q7 puts the app validator inside the lab. FR-4.1 AC2 said the supervisor runs them and "labs never see" them. Who runs holdout scenarios? Proposal: the app validator runs them; the dev agent never sees them; the supervisor sees the results. Audience: PO. | V-DARK (C16), Q7 | "the app validator runs them, the dev agent never sees them, and the supervisor sees the results." | Answered |

Technical items T1–T12 are in [confirm-tech.md](confirm-tech.md).

Status values: `Open`, `Answered`, `Partly answered`, `Confirm with PO`, `Confirm with tech lead`, `Story ignored`.
