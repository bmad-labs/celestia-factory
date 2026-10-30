# AI Software Factory — Technical Items for Tech Lead

For: TanNT, as tech lead. Business items for the PO are in [confirm-po.md](confirm-po.md).
From: intent reading and background research, 2026-10-29.

Each row has the gap, our proposal, and the answer (verbatim; later answers after `/`). `fr.md` points to these rows as **Technical (T#)**. These items feed the architecture step; they do not change what the user sees.

| T | Area | Gap | Our proposal | Your answer | Status |
| --- | --- | --- | --- | --- | --- |
| T1 | Runtime | C5 says a Claude Code skill starts the factory. Q1 says it must keep working after Claude Code is closed. RESEARCH: Claude Code agent teams are experimental and cannot nest (one team per session, fixed lead, no teammates in headless mode, no teammate resume after restart). The delivery manager → lab → review lead → operations director chain cannot run as one team. | A small background runner (for example a macOS launchd job), started and controlled by the skill, launches a separate Claude Code session per role on a schedule. All state lives in files, so any session can stop and restart. Compare with Archon workflows and `/loop` before deciding. | "OK background runner. Using tmux" | Answered |
| T2 | State location | IDEA asks for agent diaries, lab and factory channels, lab and factory wikis. No source says where they live. | A `.factory/` folder in the product repo. Wikis and decision lists are committed. Raw channels and journals stay local and roll over by size. | ".factory/ / "All of .factory/. The rolled oversize will be archive. Never delete" | Answered |
| T3 | Channel format | IDEA: "each files is a channel". Many agents may write one file at once. RESEARCH: stale status is the usual failure. | One append-only file per channel. Each entry: id, from, to, time, topic, status, refs (links, not pasted text). Lock the file on write. Each channel has an owner who closes or summarizes old entries. | "Using claude code hook. to check if they agent able to write to file or append-only. The file will hold the list of member agent and configuration like public or private channel. Public channel mean other agent can join. Have scripts to control the communication files." | Answered |
| T4 | Agent settings | IDEA: "compact percent effecioncy". Meaning and storage not defined. | "Compact percent" = share of the context window at which the agent compacts. One settings file per role: model, effort, compact percent. Settings are factory rules (change by PR, Q24). | "Yes. that mean the threshole to trigger compact of each role is differences to maximize the effecioncy while keep good quality" | Answered |
| T5 | Wiki writing | IDEA wants Karpathy-style wikis. RESEARCH: Karpathy's pattern assumes one maintainer; many writers make it inconsistent. | Update (C33): every agent writes its own wiki updates at its final save; the keeper keeps the wiki consistent. Each wiki has `index.md`, an append-only `log.md`, and topic pages. One keeper per wiki: the leader for a lab wiki, the administrator for the factory wiki. Others write diaries; the keeper promotes content with a link back. Reuse `.agents/skills/to-wiki`. | "lab wiki is share, factory wiki is owner librariant, this agent receive the proposal (file) from other agent to add that to the wiki / "administrator. When wakeup it will check all proposal, category, organize them into the wiki" | Answered |
| T6 | Holdout storage | C11: the builder must not see holdout scenarios. Q28: the app validator runs them, the dev agent never sees them, the review lead sees the results. The dev agent works in the repo and can read any file there. | Keep holdout scenarios outside the repo working copy. Only the app validator session gets the path. The review lead gets the results, not the scenarios. | "Keep inside repo. But add claude hook to restrict agent that not allow to read" | Answered |
| T7 | Parallel work | RESEARCH: parallel agents that change the same code break. IDEA lab channels name dev1 and dev2. | Each story gets its own branch and working copy. The PO agent marks stories that touch the same area to run one after another. | "Ok" | Answered |
| T8 | Review Lead context | RESEARCH: a reviewer with fresh context catches more; it needs a reply path so the coder can contest out-of-scope comments. | Each review starts a new review lead session. Update (C31): the review lead session now lasts one epic and restarts with a handover note; each PR review inside it still sees only the Blueprint, story, diff and holdout results. It reads the Blueprint, the story, the PR diff and the holdout scenarios, not lab diaries. Consider a different model from the lab developer. | "Yes" | Answered |
| T9 | Agent interviews | IDEA: operations director interviews agents. Agent sessions are short-lived. | The operations director posts questions to a factory channel. Each role answers in its next session. No long-lived sessions. | "Yes" | Answered |
| T10 | BMAD reuse | IDEA: factory uses BMAD-METHOD workflows. | Lab loop from `bmad-build-auto`; review from `bmad-code-review`; split from `bmad-create-epics-and-stories`; Blueprint changes from `bmad-correct-course`; board from `.agents/skills/github-sync`. | "deep-recon for research, bmad-architecture for architecture agent,..." | Answered |
| T11 | Agent identity | V-ORG: agents often use the human's GitHub account, so commits cannot show agent vs human. | Each commit and PR comment names the role that wrote it (prefix or commit trailer). A separate bot account is v2. | "Yes" | Answered |
| T12 | Board sync | C12: plan and progress on GitHub through `github-sync`. No source says when it syncs. | Sync on each story status change and once per runner loop. Story status values: planned, claimed, in review, changes asked, waiting for user, merged to staging, done. | "Yes" | Answered |

## Decisions

How we read the answers. Please correct any row we read wrong.

| T | Decision |
| --- | --- |
| T1 | A background runner, started by the factory skill, runs each agent role as its own Claude Code session inside tmux. The factory keeps running when the Claude Code chat is closed. |
| T2 | Factory state lives in `.factory/` in the product repo, and all of `.factory/` is committed to git. Files that grow too big roll over into an archive. Nothing is ever deleted. |
| T3 | Each channel is a file in `.factory/`. Claude Code hooks check, on every write, that the agent is allowed to write to that channel and that the write only appends. Each channel file holds its member list and its settings: public (any agent can join) or private (members only). Scripts create channels, add members, and append messages. |
| T4 | Each role has its own compact threshold, tuned so the role works efficiently and keeps good quality. Stored with model and effort in the role's settings. |
| T5 | Lab wikis are shared: lab agents (and the delivery manager) write them directly. The factory wiki has one owner, the librarian: other agents send it a wiki proposal (a file). The librarian is the operations director: each time it wakes up, it checks all waiting proposals, sorts them into categories, and organizes them into the factory wiki. |
| T6 | Holdout scenarios stay inside the repo. A Claude Code hook blocks every agent that is not allowed to read them (only the app validator may read them). |
| T7 | Each story gets its own branch and working copy; the PO agent orders stories that touch the same area one after another. |
| T8 | Review Lead session per epic with handover (C31); each review sees only the Blueprint, story, diff and holdout results; the review lead uses a different model from the dev agent. |
| T9 | The operations director posts interview questions in a factory channel; each role answers in its next session. |
| T10 | Reuse BMAD skills per role: `bmad-deep-recon` for research, `bmad-architecture` for the Architect agent, and the rest as listed in PRD addendum L and M. |
| T11 | Each commit and PR comment names the role that wrote it; a separate bot account is v2. |
| T12 | The board syncs on every story status change and once per runner loop. The board shows the BMAD story statuses (PRD FR-30). |

## Still open

None. All technical items are answered.
