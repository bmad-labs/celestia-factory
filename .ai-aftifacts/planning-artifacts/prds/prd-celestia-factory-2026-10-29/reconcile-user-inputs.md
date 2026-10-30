# Input Reconciliation: User Inputs vs PRD

Date: 2026-10-29
Checked: `prd.md`, `addendum.md` (this folder).
Against: the user's own inputs:
- IDEA = `intent/ai-software-factory/sources/factory-idea.md`
- CHAT = `intent/ai-software-factory/sources/user-answers.md` (A1–A17)
- The decided intent set: `memlog.md` (Q1–Q28, C1–C17), `fr.md`, `nfr.md`, `confirm-po.md`. C17: all remaining proposals accepted.

Each gap gives: what the input says (quote and source), what the PRD says or lacks (section and line), and a fix. Severity: **High** = contradicts a decision or drops a user statement with no home. **Medium** = distorted or only in prose, not a requirement. **Low** = wording or term drift.

## Summary

| # | Sev | Gap | PRD location |
| --- | --- | --- | --- |
| G1 | High | The two "Best practices" lines (say what you care about; build clear thinking into the product) and intent NFR-1.3, NFR-3.2, NFR-3.3 have no FR or NFR. They appear only as Vision prose. | §1, §8 |
| G2 | High | Vision promises asking "in batches, on the User's schedule". Q17 rejected batching: notify only when a decision or rescue is needed, no daily limit. | §1 line 23 |
| G3 | High | Agent interviews (FR-24) are moved out of MVP in §6.2, but §6.1 lists FR-23 – FR-26 as in scope. IDEA names interviews as a core Administrator job, and Q25 decided how they work. Administrator web research and "own opinion" have no FR. | §6.1, §6.2, §4.8 |
| G4 | High | Holdout Scenarios leak. The Glossary puts them inside the Blueprint, and FR-15 tells every Agent, the Dev Agent included, to look in the Blueprint first. FR-9 and the Supervisor glossary entry say the Supervisor checks "against the Holdout Scenarios" (Q28: it sees results only). Q12 (the user writes them; the PO may draft) is missing. | §3, FR-8, FR-9, FR-15 |
| G5 | Medium | Technical items that are still open (T3, T5, T7, T8, T12) are written as decided FRs with no `[ASSUMPTION]` tag: Channel header, Curator, Wiki structure, "green CI", "within one loop". | FR-6, FR-12, FR-19, FR-22, §3 |
| G6 | Medium | Feature, Lab and Lab-count terms drift. "Epic by Epic" should be by Feature (Q4). "Many Labs at once" and "One Lab loop" disagree with Q5 (one or two Labs). "Lab Wikis kept after the Feature ends" assumes a Lab lives for a Feature, but a Lab builds one Story. The Channel example "dev1-to-tester" uses an undefined term. | §1, §3, §4.2, §6.1, FR-22 |
| G7 | Medium | "Working in team to solving complex problem, choosing the best approach" is reduced to "ask the team" plus a Leader tie-break. No requirement covers agents working a hard problem together. | §4.6, FR-16 |
| G8 | Low | C13 lists "holdout pass rate" as its own measure. The PRD folds it into SM-2. | §7 |
| G9 | Low | Smaller drops: "suggestions" left out of Supervisor comment types; "lessons" left out of the Diary glossary entry; "each week" vs daily improvement; SM-1 gains "after the first Feature"; NFR-2 "no writes to Protected Files" vs the PRs that change them; per-agent vs per-Role settings; Lab and Factory channel folders not stated; CHAT not listed as an input. | various |

## Gaps in detail

### G1 — The "Best practices" lines and "what the user cares about" have no requirement (High)

**Input says**
- IDEA "Best practices to make agent work better": "Express what you care about clearly. The more agent understand what we care about, the better result" and "Clear thinking and embedded the clear thinking into the product".
- intent.md "Why": "What the user cares about most (IDEA 'Best practices')".
- nfr.md NFR-1.3 [S]: "Clear thinking is built into the product: agents state what they understood before they build, and record why they chose an approach."
- nfr.md NFR-3.2 [S, P]: "Agents say clearly what they care about and what they understood; the user's stated priorities are written where all agents read them."
- nfr.md NFR-3.3 [P, accepted via C17 scope of nfr]: "Agents use the Blueprint's terms the same way everywhere."
- Context line in IDEA: "I want to improve the agent communication and build AI software factory." Agent communication is a goal in its own right, not only a way to reach the factory.

**PRD says or lacks**
- §1 Vision line 23 covers it in prose only: "the Factory treats clear communication as its core skill: it states what it understood, records every decision".
- No FR or §8 NFR requires an Agent to state its understanding before it builds. FR-8 (line 133) asks the PR description to say "what was built, what was decided and why". That comes after building, not before.
- Nothing gives the user a place to write what they care about (priorities, taste, quality bar) that every Agent reads.
- "Embedded the clear thinking into the product" has no requirement. NFR-5 Maintainability (line 284) is close but asks only about simplicity.
- §0 line 13 "Terms in §3 Glossary are used exactly" governs the PRD's own wording. It does not require Agents to use the Blueprint's terms.

**Fix.** Add a cross-cutting requirement block, for example "NFR-6 Shared intent and clear thinking":
- (a) The Blueprint, or a User-owned Protected File, holds "What the User cares about". Every Agent reads it at the start of its session.
- (b) Before building, the Dev Agent writes a short statement of what it understood the Story to mean and what matters most. The Supervisor checks the PR against that statement.
- (c) Every decision record says why the approach was chosen.
- (d) Agents use the Blueprint's glossary terms, with no synonyms, in code, PRs and Channels.

Link these to the IDEA "Best practices" lines, and name agent communication as a goal in §1.

### G2 — "In batches, on the User's schedule" contradicts Q17 (High)

**Input says**
- memlog Q17. The proposal "questions wait in one batch; at most two notifications a day" was not accepted. The answer was "When need decision or need to recuse".
- confirm-po Q17: "You get a notification only when a decision or a rescue is needed. No daily limit."

**PRD says.** §1 Vision line 23: "asks the User in plain words, in batches, on the User's schedule". The Glossary "Inbox" (line 75) and the FR-17 title "Structured Escalations in one Inbox" carry the research idea of a "batched inbox" (`.memlog.md` line 13). FR-17 line 184 itself is correct.

**Fix.** Replace "in batches, on the User's schedule" with "only when a decision or a rescue is needed". Keep "Inbox" only as the name of the set of open GitHub issues, with no batching meaning. (intent.md line 41 says "in batches" too; it should be fixed the same way.)

### G3 — Agent interviews deferred against decided scope; Administrator research has no FR (High)

**Input says**
- IDEA: the Administrator will "interview the other agents to understand what they need to do the job better. It collect and analyze everything, then research the best practices people do on the internet and with it own opinion."
- Q25, decided: "interview questions and answers stay in a factory channel; the daily report has a short summary."
- fr.md FR-8.2 AC1 (interview) and AC2 (research best practice on the internet and add its own opinion), both tagged [S].

**PRD says**
- §6.1 line 253 puts "Daily Administrator report and Proposals (FR-23 – FR-26)" in scope. That range includes FR-24.
- §6.2 line 257 then says "Agent interviews by the Administrator (FR-24) may follow after the daily report works". The two sections contradict each other, and the user never agreed to defer interviews.
- Web research and "its own view" appear only in the §4.8 description (line 215). No FR requires them, so they will not reach epics.
- "Analyze the efficiency of the factory" (IDEA) is not an FR either. FR-23 asks for "metrics, what went well, what went wrong".

**Fix.** Remove the FR-24 deferral from §6.2, or move it to §9 Open Questions as a question for the user. Add FR-23 bullets:
- (a) it reads the operation history, Feature progress, all Diaries and development metrics, and analyses Factory efficiency;
- (b) it researches outside best practice and states its own opinion in each Proposal.

### G4 — Holdout Scenario visibility and authorship are inconsistent (High)

**Input says**
- C11: holdout scenarios, "yes".
- Q28: "the app validator runs them, the dev agent never sees them, and the supervisor sees the results."
- Q12, accepted: "the user writes them as part of the Blueprint. The PO agent may draft some for the user to approve; labs never see them" (fr.md line 169).
- IDEA Communication model: agents must look for answers in the "project spec, intent, prd, architecture, technical design".
- confirm-tech T6: the scenarios are kept outside the repo working copy; the Supervisor gets results, not scenarios.

**PRD says**
- §3 Glossary "Blueprint" (line 50) includes Holdout Scenarios. FR-15 and the §4.6 description (line 171) tell every Agent to look in the Blueprint first. Read together, the Dev Agent is told to read the Blueprint, which holds the holdouts. The PRD never says the holdouts are cut out of the Dev Agent's view.
- §3 "Supervisor" (line 65) says it "Reviews each PR against the Blueprint and the Holdout Scenarios". FR-9 (line 141) says it checks "against ... the Holdout Scenarios". Q28 and §4.4 (line 138) say it sees the results only.
- §3 "App Validator" (line 63) and the FR-8 bullet (line 132) list only acceptance criteria. Running holdouts appears only under the Holdout Scenario glossary entry.
- Q12 is missing. No FR says who writes Holdout Scenarios or that the PO Agent may draft them for the user to approve. The §10 list of accepted picks (line 301) also leaves Q12 out.

**Fix**
- Glossary "Supervisor" and FR-9 should say "against the Blueprint, the Story and the Holdout Scenario results".
- Glossary "App Validator" and FR-8 should add "runs the Holdout Scenarios".
- FR-15 should add: "The Dev Agent's Blueprint view excludes Holdout Scenarios" (point to T6 for how).
- Add an FR or a FR-4 bullet: "The User writes Holdout Scenarios as part of the Blueprint. The PO Agent may draft some; a draft counts only after a User Decision Record."

### G5 — Open technical items written as decided requirements (Medium)

**Input says.** confirm-tech.md: T1–T12 all "Open", "No answers yet". C15 and the memlog header say videos and research are "background: they give proposals (tag P), never rules". C8 says only "The supervisor approves a PR. Then the PR merges into a staging branch".

**PRD says.** These are written as firm FRs with no `[ASSUMPTION]` tag:
- FR-19 line 194: Channel entry has "sender, receiver, time, topic and status" and entries link instead of pasting. This is T3, open.
- FR-22 line 208: "index, an append-only log, and topic pages". Glossary "Curator" (line 73) fixes the Leader as Lab Wiki keeper and the Administrator as Factory Wiki keeper. FR-22 line 209 says "Only the Curator writes". All of this is T5, open. fr.md tags the one-keeper rule as [P], not accepted by any Q.
- FR-12 line 154: "An approved PR with green CI merges". FR-8 line 131: "the project's CI pass". C8 adds no CI gate, and no source says the product has CI.
- FR-6 line 119: "within one loop". This is T12, open.
- §4.4 line 138: "fresh eyes". FR-15 line 175: "rejected by the receiving Agent". Both come from research and are untagged.
- §10 (lines 294–299) lists only four assumptions.

**Fix.** Tag each of these `[ASSUMPTION]` with the T# reference and add them to §10. Or move the format detail (Channel header, Wiki layout) to the addendum and keep the PRD wording at the level the user set, for example "one file per Channel" and "Karpathy-style Wiki". Make "green CI" conditional: "and the project's automated checks, if any, pass".

### G6 — Feature / Lab / Lab-count term drift (Medium)

**Input says**
- Q4: "feature is feature user request. it can be MVP, epic".
- Q5, accepted: "start with one or two labs. Add more after the first feature passes the user's test."
- Q7: lab = "dev agent, app validator". fr.md and confirm-po: "A lab builds one story."
- IDEA Lab design channels: "general, dev1->dev2, dev1 -> validator".

**PRD says**
- §1 line 21: "delivers working, reviewed code to GitHub, Epic by Epic". The unit is the Feature (MVP or Epic).
- §4.2 line 105: "so many Labs can work at once without colliding". §6.1 line 249: "One Lab loop". §6.2 line 256 agrees with Q5. That gives three different statements about Lab count.
- FR-22 line 211: "Lab Wikis are kept after the Feature ends". This assumes a Lab lives for a Feature, but the Glossary (line 61) says a Lab builds one Story at a time. Whether a Lab persists across Stories is not defined.
- §3 "Channel" line 70 uses the example `dev1-to-tester`. "Tester" is not a defined Role; it should be App Validator. With one Dev Agent per Lab (Q7), IDEA's "dev1->dev2" can only be a cross-Lab channel. The PRD never says so.

**Fix**
- Change "Epic by Epic" to "Feature by Feature".
- Change §4.2 to "so Labs can work in parallel without colliding" and §6.1 to "One or two Labs (Q5)".
- Define in §3 whether a Lab is long-lived (takes Story after Story and keeps its Wiki) or per-Story, and align FR-22.
- Change the Channel example to `dev-to-app-validator` and add `lab1-to-lab2` (or `leader`) for cross-Lab talk.

### G7 — "Working in team, choosing the best approach" reduced to escalation routing (Medium)

**Input says.** IDEA Communication model: "The agent try their best to finished the job, working in team to solving complex problem, choosing the best approach to overcome the situation." fr.md FR-6.2 AC1 [S]: "the team works together to decide".

**PRD says.** §4.6 line 171: "Next they ask their team." FR-16 line 180 covers only the Leader tie-break. No requirement asks Agents to work a hard problem together (for example the Dev Agent consulting the Architect Agent, or Labs comparing approaches) before anything goes up. The Architect Agent's "Answers technical-design questions" role (line 56) is not linked to any FR.

**Fix.** Add an FR between FR-15 and FR-16: "When a Story hits a problem the documents do not answer, the Dev Agent works it with its team (App Validator, Architect Agent for design, Leader). They write the options and the chosen approach with reasons in a Channel before any Escalation."

### G8 — Holdout pass rate measure folded away (Low)

**Input says.** C13: "Measures: user interruptions, PRs merged without help, holdout pass rate, plus accuracy and quality." nfr.md NFR-8.3 keeps it as its own row (target open).

**PRD says.** §7 SM-2 (line 264) combines acceptance criteria and Holdout pass. There is no separate holdout pass rate.

**Fix.** Split SM-2 into a Story-criteria pass rate and a Holdout Scenario pass rate, or add SM-2b. The holdout rate is the only measure the builder cannot game.

### G9 — Smaller drops and wording drift (Low)

| Input | PRD | Fix |
| --- | --- | --- |
| IDEA: Supervisor comments on "things wrong, not good enough, improvement, suggestions" | §4.4 line 138 drops "suggestions" | Add "and suggestions". |
| Q21: diary = "dated journal, decisions with reasons, lessons learned" | Glossary "Diary" line 71: "journal entries and decisions" (FR-21 is correct) | Add "lessons learned" to the Glossary entry. |
| C9 / A10: administrator runs "Everyday". IDEA: "better and better overtime" | §2.1 line 33: "gets better each week" | Change to "over time, from daily reviews". |
| Q26: "interruptions 10 or fewer a week" | SM-1 line 263 adds "after the first Feature" | Remove the qualifier or note it as `[ASSUMPTION]`. |
| C10 / Q24: changes to protected files go by PR the user merges | NFR-2 line 281: "No Agent writes to ... Protected Files", yet FR-25 and FR-26 have Agents write them on PR branches | Change to "No Agent changes Protected Files on any branch the Factory runs from; changes go only through a PR the User merges". |
| IDEA: "Each agent have specific config for model, effort and compact percent" | FR-3 line 100: per Role | Acceptable, but say that every Agent of a Role shares one Agent Profile, or allow a per-Agent override. |
| IDEA Lab design and Factory design: each Lab and the Factory have their own channel folder | FR-19 has no per-Lab or Factory channel folders | Add a bullet: "Each Lab and the Factory have their own Channel folder." |
| C15: IDEA and CHAT are the main sources; videos and research are background only | §0 line 15 lists the idea, videos and research as equal inputs and leaves out CHAT (A1–A17) | List CHAT and the intent set as primary, and videos and research as background. |

## Checked and consistent

Q1 (runs with Claude Code closed): FR-2. Q2: FR-1. Q3: FR-5. Q6: Glossary Leader. Q8: FR-8. Q9: §4.4 (not the Lab's Diary). Q10 and C16: FR-11. Q11: FR-17. Q13: FR-12. Q14: FR-13. Q15: FR-16. Q16: FR-16. Q18 and N5: FR-17, FR-18. Q19: FR-20. Q20: FR-19. Q22: FR-22. Q23: FR-25. Q24: FR-25 and §5. Q26 targets: SM-1 to SM-4. Q27: NFR-3. C5 and A6: FR-1. C6 and A7: Glossary Blueprint. C7: FR-4. C8 and A9: FR-12 to FR-14. C12 and A13: FR-6, FR-17. C14: §5. "Not like vibe coding" (A4 and C3): §1 and NFR-5. Plain words to the user (IDEA, Q19): FR-20 and FR-13.
