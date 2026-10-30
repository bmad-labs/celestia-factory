# AI Software Factory — Items for PO

For: TanNT, as PO of the AI Software Factory.
From: intent reading, 2026-10-29. Updated after all your answers. All business items are answered.

We read your factory idea and your chat answers. The videos and the web research were background only. This page has the business items left. Technical items are in [confirm-tech.md](confirm-tech.md).

1. [How we read your answers](#1-how-we-read-your-answers) — please correct any row we read wrong
2. [Picks you accepted](#2-picks-you-accepted)
3. [New rules from your picks](#3-new-rules-from-your-picks)

To change a decision, reply in chat with the Q number and the new rule.

Terms used here:
- **Blueprint** = your BMAD documents for one project: intent, PRD, spec, architecture, technical design.
- **Feature** = what you ask for. It can be an MVP or an epic.
- **Epic** = a group of stories.
- **Story** = one piece of work; one GitHub issue and one pull request (PR).
- **Lab** = one dev agent and one app validator. A lab builds one story.
- **App validator** = the lab agent that uses the app like a user would.
- **Delivery Manager** = the one agent that runs all labs and talks with the review lead.
- **Review Lead** = the agent that reviews each PR against the Blueprint.
- **Operations Director** = the top agent that studies the factory and proposes changes.
- **Holdout scenario** = a check you keep hidden from the builder, so it cannot build only to pass it.
- **Staging branch** = the place where approved work collects before you test it. Never main.
- **Review cycle** = the review lead sends the work back to the start of the loop, and the story goes round again.

## 1. How we read your answers

| Q | Your answer | How we read it |
| --- | --- | --- |
| Q1 | "yes" | The factory keeps working after you close Claude Code, while the computer is on. |
| Q4 | "feature is feature user request. it can be MVP, epic" | A feature is what you ask for: an MVP or an epic. The delivery manager reports to you when a feature is done. |
| Q6 | "1 leader for whole factory" | One delivery manager runs all labs. |
| Q7 | "dev agent, app validator" | Each lab has one dev agent and one app validator. One code writer per story. |
| Q10 | "The red arrow here" (loop diagram) | One cycle = the review lead's review sends the work back to the start of the loop. The story goes through build, app validation and review again. After 5 cycles, you get a rescue request (changed from 3, C26). |
| Q15 | "leader, supervisor and higer agents" / "Yes" | The delivery manager, the review lead and the operations director may ask you. The PO agent and the Architect agent reach you only through Blueprint PRs. Lab agents never ask you. |
| Q17 | "When need decision or need to recuse" | You get a notification only when a decision or a rescue is needed. No daily limit. Status updates never notify you. |
| Q24 | "user" / "yes" | You approve every change to factory rules, agent settings and skills. Every merged change can be undone. |
| Q28 | "the app validator runs them, the dev agent never sees them, and the supervisor sees the results." | As written. |

## 2. Picks you accepted

You chose "accept all picks". Each pick below is now a decision.

| Q | Topic | Decision |
| --- | --- | --- |
| Q2 | Missing Blueprint parts | No start without intent, PRD, architecture and technical design. Spec and holdout scenarios are optional; the factory warns you once. |
| Q3 | Approve the split | You approve the first split once. Changes inside an epic need no approval. A new epic does. |
| Q5 | Labs at once | Start with one or two labs. Add more after the first feature passes your test. |
| Q8 | Lab loop order | Plan, code, test, self-review, app validation; back to plan or code when something fails. |
| Q9 | What the review lead checks | The Blueprint, the story's acceptance criteria and the holdout results. Not the lab's own notes. |
| Q11 | While a rescue waits | That story waits. Other stories keep going. You answer on the GitHub issue. |
| Q12 | Who writes holdout scenarios | You, as part of the Blueprint. The PO agent may draft some for you to approve. |
| Q13 | Staging to main | You move a tested release from staging to main by hand. |
| Q14 | Feature report | One GitHub issue per finished feature, assigned to you: what was built, how to try it, what to check. |
| Q16 | When the team "cannot decide" | The delivery manager decides after the team talks. It asks you only when the choice changes what the Blueprint means or is hard to undo. |
| Q18 | When you do not answer | Each question has a default and a deadline. After the deadline the factory uses the default only if it is marked safe. Else the story waits. |
| Q19 | Plain words in PRs | Every text for you, PRs included, starts with a plain summary. Detail sits below. |
| Q20 | When to open a GitHub issue | One per story, per question to you, per problem you find, per decision that must last beyond one PR. |
| Q21 | Diary and journal | One folder per agent, called the diary: a dated journal, decisions with reasons, lessons learned. |
| Q22 | Factory wiki text | The factory wiki holds memory of the whole factory. |
| Q23 | Who opens a Blueprint PR | The operations director sends findings to the PO or Architect agent; they open the PR. |
| Q25 | Agent interviews | Questions and answers stay in a factory channel; the daily report has a summary. |
| Q26 | Targets | Accuracy 90% or more. Quality going down each feature. Interruptions 10 or fewer a week. PRs merged without your help 80% or more. |
| Q27 | Budget | You set a daily money or token budget. At 90% the factory starts no new story and tells you. You fill in the amount. |

## 3. New rules from your picks

| # | Rule | Where it goes | Q |
| --- | --- | --- | --- |
| N1 | You approve the first split before any code. | Plan and split | Q3 |
| N2 | Each question to you has a default and a deadline. | Communication | Q18 |
| N4 | The factory stops starting new stories near the daily budget. | Cost | Q27 |
| N5 | An agent saying "the user said yes" never counts as your yes. Only your own written answer counts. | Communication | Q18 |

Nothing is left for you on this page. Technical items are in [confirm-tech.md](confirm-tech.md).
