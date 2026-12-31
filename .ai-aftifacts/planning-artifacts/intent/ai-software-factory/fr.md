# AI Software Factory — Functional Requirements

Each FR links to its source. AC = acceptance criteria. The sources have no written AC, so each AC carries a tag: **S** = IDEA text, **D** = decision from CHAT (C#), **P** = our proposal (waiting for approval), **?** = open.
Business intent: [intent.md](intent.md).

**Decision** lines = answers ([memlog.md](memlog.md)). **Technical (T#)** = technical item ([confirm-tech.md](confirm-tech.md)). Open business items point to Q# in [confirm-po.md](confirm-po.md).

**Decision (C18):** the factory runs on BMAD-METHOD for project management and documents (BMAD-DOCS): the PO agent writes the ticket tree, each lab builds one ticket with `bmad-build-auto`, and the delivery manager picks tickets and marks them done.

Background sources (proposals only): V-FOCUS, V-HARNESS, V-DARK, V-ORG, V-SKILL, RESEARCH.

## F1 — Start the factory from a Blueprint

Terms: **Blueprint** = the user's BMAD documents for one project: intent, PRD, spec, architecture, technical design (C6). **Factory** = the organized agents and workflows that deliver software from a Blueprint (IDEA "Define").

### FR-1.1 Start from Claude Code

Source: CHAT A6 — "A skill therefore I can open claude code and ask it to start factory". IDEA "Imagination".

- As the user
- I want to open Claude Code and ask it to start the factory on my Blueprint
- So that the factory builds the product without me running each agent

**AC1 — Start by request** [D C5]
- **Given** a finished Blueprint in the project
- **When** the user asks Claude Code to start the factory
- **Then** the factory starts work on that Blueprint

**AC2 — Missing Blueprint part** [D Q2]
- **Given** the Blueprint has no intent, PRD, architecture or technical design
- **When** the user starts the factory
- **Then** the factory does not start
- **And** it tells the user in plain words which part is missing

**Decision (C6):** one Blueprint covers the whole project, not one release.

**Decision (Q1):** the factory keeps working after the user closes Claude Code. It runs while the computer is on.

**Decision (Q2):** no start without intent, PRD, architecture and technical design. Spec and holdout scenarios are optional; the factory warns the user once.

**Technical (T1):** how the factory keeps running.

### FR-1.2 Pause, resume, status

Source: none. Proposal from V-FOCUS (the user checks in on the user's own schedule).

- As the user
- I want to pause, resume and ask for status in plain words
- So that I control the factory without watching it

**AC1 — Pause** [P]
- **Given** the factory is running
- **When** the user asks to pause
- **Then** no new story starts
- **And** running stories stop at a safe point

**AC2 — Resume after a stop** [P]
- **Given** the factory stopped (pause, crash or restart)
- **When** the user asks to resume
- **Then** work continues from the last saved state
- **And** no story is lost or done twice

## F2 — Plan and split the Blueprint

Terms: **Feature** = what the user asks for; it can be an MVP or an epic (Q4). **Epic** = a group of stories. **Story** = one unit of work; one GitHub issue and one PR.

### FR-2.1 PO agent splits the Blueprint

Source: CHAT A8 (C7). V-DARK Part 1.

- As the user
- I want the PO agent to split my Blueprint into epics and stories
- So that labs can build in small, checkable pieces

**AC1 — Split** [D C7]
- **Given** the factory has started on a Blueprint
- **When** the PO agent plans
- **Then** it splits the Blueprint into epics and stories

**AC2 — Story content** [P]
- **Given** a story is created
- **Then** it has a problem statement, checkable acceptance criteria, its dependencies, and a link to the Blueprint section it comes from

**AC3 — User approves the split** [D Q3]
- **Given** the first split is ready
- **When** the user approves it
- **Then** labs may start
- **And** no code is written before this approval

**Decision (Q3):** the user approves the first split once. Changes inside an epic need no approval. A new epic does.

**Decision (Q5):** start with one or two labs. Add more after the first feature passes the user's test.

**Technical (T7):** stories that touch the same code area.

## F3 — Lab build loop

Terms: **Lab** = a small team of agents that builds one story: one **dev agent** and one **app validator** (Q7). **App validator** = uses the app like a user would (V-DARK).

### FR-3.1 Lab builds a story until its checks pass

Source: IDEA "Imagination" — "planning -> coding -> review -> testing -> back to planning or coding, until all the thing passed. They delivery the pull request." and "coding->test->self-review -> coding -> .... Until their story finished."

- As the user
- I want each lab to work like a developer until its story is done
- So that each PR is already tested and self-reviewed

**AC1 — Loop until pass** [S]
- **Given** a lab has a story
- **When** it works on the story
- **Then** it loops through planning, coding, testing and self-review
- **And** it goes back to planning or coding until all checks pass

**AC2 — Deliver a PR** [S]
- **Given** all lab checks pass
- **Then** the lab opens a pull request on GitHub for the story

**AC3 — One story per lab, one code writer** [D Q7]
- **Given** a lab claims a story
- **Then** no other lab can claim it
- **And** only one developer writes code for that story

**Decision (Q7):** a lab has one dev agent and one app validator.

**AC4 — App validation** [D Q7, P V-DARK]
- **Given** the dev agent finished a version of the story
- **When** the app validator checks it
- **Then** it uses the app like a user and checks the story's acceptance criteria
- **And** it runs the holdout scenarios (Q28)

**AC5 — Stuck lab** [P]
- **Given** the lab loop does not pass after a set number of tries
- **Then** the lab reports to the delivery manager instead of looping on

**Decision (Q8):** the loop is plan, code, test, self-review, app validation; back to plan or code when something fails.

**Technical (T10):** which BMAD skills the lab uses. **Technical (T7):** how labs avoid changing the same files.

## F4 — Review Lead review and fix cycles

Terms: **Review Lead** = higher-level agent that reviews each PR. **Review cycle** = the review lead sends the work back to the start of the loop, and the story goes round the loop again (Q10). **Holdout scenario** = a check in the Blueprint that labs never see (C11).

### FR-4.1 Review Lead reviews each PR

Source: IDEA "Imagination" — "It will review the pull request against the user blueprint and plan. Commenting the things wrong, not good enough, improvement, suggestions."

- As the user
- I want a separate agent to check each PR against my Blueprint
- So that the product matches what I asked for

**AC1 — Review against the Blueprint** [S]
- **Given** a lab opened a PR
- **When** the review lead reviews it
- **Then** it checks the PR against the Blueprint and the plan
- **And** it comments on what is wrong, not good enough, can improve, and suggestions

**AC2 — Holdout scenarios** [D C11]
- **Given** the Blueprint has holdout scenarios
- **When** the review lead reviews a PR
- **Then** the holdout scenarios are checked
- **And** the lab never sees their content

**Decision (Q28):** the app validator runs the holdout scenarios. The dev agent never sees them. The review lead sees the results.

**AC3 — Comment cites its reason** [P]
- **Given** the review lead writes a comment
- **Then** the comment names the Blueprint section, story criterion or holdout scenario behind it

**AC4 — Full review, one point per inline comment** [D C21]
- **Given** the review lead reviews a PR
- **Then** it reviews every changed file and line
- **And** it posts each finding as its own comment on the code line it is about, when possible
- **And** no comment holds several points; the overall review message is short

**Decision (Q9):** the review lead checks the Blueprint, the story's acceptance criteria and the holdout results. Not the lab's own notes.

**Decision (Q12):** the user writes holdout scenarios as part of the Blueprint. The PO agent may draft some for the user to approve.

**Technical (T6):** where holdout scenarios are kept. **Technical (T8):** what the review lead reads, and its model.

### FR-4.2 Delivery Manager handles comments

Source: IDEA "Imagination" — "The leader agent of the lower layer capture the comment, it can feedback to ask the supervisor for deeper intent and reason or update/replan to the labs for implementation."

- As the user
- I want the delivery manager to sort out review comments with the review lead and the labs
- So that I am not pulled into every review

**AC1 — Ask why** [S]
- **Given** the review lead commented on a PR
- **When** the delivery manager needs the deeper intent
- **Then** the delivery manager asks the review lead for the reason

**AC2 — Replan** [S]
- **Given** the review lead commented on a PR
- **When** the delivery manager agrees
- **Then** the delivery manager updates the plan and sends it to the lab

**AC3 — Push back** [P]
- **Given** a comment is outside the story's scope
- **Then** the delivery manager can contest it, with the reason, in the PR

**AC4 — Visible** [S]
- **Given** a decision is about a PR
- **Then** it is written in that PR

**Decision (Q6):** one delivery manager for the whole factory. It handles comments for all labs.

### FR-4.3 Cap at five cycles, then ask the user

Source: IDEA "Imagination" — "If the PR cannot merge during 3 feature back and fix cycles. Then notify to user for recure."

- As the user
- I want to hear about a PR only when the factory cannot fix it in 5 cycles
- So that I spend focus only where it is needed

**AC1 — Notify after 5 cycles** [S, D C26]
- **Given** a PR is not approved after 5 cycles
- **Then** the user gets a rescue request

**AC2 — Rescue request content** [P]
- **Given** a rescue request is sent
- **Then** it says in plain words what was tried, where the review lead and the lab disagree, the options, and a recommendation

**Decision (Q10):** one cycle = the review lead's review sends the work back to the start of the loop (the red arrow from Code review to Pick in the V-DARK loop diagram, C16). The story then goes through build, app validation and review again. After 3 such cycles, the user gets a rescue request.

**Decision (C26):** the limit is now 5 cycles, not 3. IDEA said 3; the user raised it.

**Decision (Q11):** the waiting story pauses. Other stories continue. The user answers on the PR, or on the GitHub issue when the question is about no PR.

### FR-4.4 Readiness grade after every merge

Source: V-ORG (14:02) — "every single time we have a pull request merged, port is going to grade that merge against the standards". CHAT C22.

- As the user
- I want each merge graded against a repo standard
- So that the repo gets extra fix stories when a merge breaks the standard (the repo grade; the PR grade is FR-4.5)

**AC1 — Grade after merge** [D C22]
- **Given** a PR merged to the staging branch
- **Then** the repo is graded Bronze, Silver or Gold by yes/no checks

**AC2 — Fix on drop, no user approval** [D C22]
- **Given** the grade dropped after a merge
- **Then** the delivery manager asks the PO agent to add a fix story first in the build order
- **And** the user is not asked

**AC3 — Tier contents** [P]
- **Given** the grade is computed
- **Then** Bronze = README, `.gitignore`, Blueprint; Silver = Bronze + CI workflow, PR template, agent-usable app; Gold = Silver + CI passing on staging + all holdout scenarios passing

### FR-4.5 PR grade before merge

Source: CHAT C23 — "The PR evaluate is for checking if the PR can be auto merge or need human to review".

- As the user
- I want each PR graded before merge
- So that safe PRs merge alone and only risky PRs come to me

**AC1 — Gold merges alone** [D C23]
- **Given** a PR passed every check and has no risk flag
- **Then** it is graded Gold and merges to the staging branch automatically
- **Given** a PR changes the technical design only
- **Then** it is graded Gold

**AC2 — Silver needs the user** [D C23]
- **Given** a PR passed every check but has a risk flag
- **Then** it is graded Silver
- **And** the delivery manager asks the user to review it, quoting the code each flag is about
- **Given** a PR changes the PRD, the spec or the architecture
- **Then** it is graded Silver

**AC3 — Bronze goes back** [D C23]
- **Given** any check fails
- **Then** the PR is graded Bronze and goes back to the lab as one review cycle
- **Given** a PR changes the intent or a holdout scenario, or conflicts with the user's intent or direction
- **Then** it is graded Bronze, and the user's setting says who merges it (AC5)

**AC4 — Checks and risk flags** [P]
- **Given** the PR grade is computed
- **Then** the checks are CI green, all acceptance criteria and holdout scenarios pass, review lead approved with no open findings; PR size and cycle count are not checks (C26)
- **And** the risk flags are an "always review" area the user lists in the Blueprint (default none), a dependency the Blueprint does not plan or an incompatible upgrade, or a breaking or unsafe database schema or public API change

**AC5 — The user sets who merges each grade** [D 2026-12-30]
- **Given** the user set a grade to merge without them
- **Then** a PR of that grade merges after its checks, and the user gets no question
- **And** a failed check still stops the merge, whatever the setting says
- **And** by default Gold merges alone, and Silver and Bronze wait for the user

**Decision (C24):** still Gold: a compatible dependency upgrade, a new dependency the Blueprint plans, a minor and safe schema or API change. A delivery manager-review lead disagreement is not a risk flag: the delivery manager and the review lead must talk until they agree before the PR is graded.

## F5 — Release on staging and user test

Terms: **Staging branch** = branch where approved PRs merge; never main (C8). **Release** = one finished feature (MVP or epic) on the staging branch (Q4).

### FR-5.1 Merge approved PRs to staging

Source: CHAT A9 — "The supervisor approves a PR. Then the PR merges into a staging branch, not main."

- As the user
- I want approved PRs to land on staging, not main
- So that I test the whole release before it counts

**AC1 — Merge to staging** [D C8]
- **Given** the review lead approved a PR
- **Then** the PR merges into the staging branch

**Decision (C23):** before merge, each PR gets a PR grade. By default Gold merges automatically and Silver waits for the user's review; a PR with a failed check goes back to the lab. See FR-4.5.

**AC2 — Never main** [D C8]
- **Given** any agent in the factory
- **Then** it never merges into main

**Decision (Q13):** the user moves a tested release from staging to main by hand.

### FR-5.2 Report a finished epic

Source: IDEA "Communication model" — "Leader agent report the progress to user when it finished epic or feature."

- As the user
- I want a plain-words report when an epic is done
- So that I know when to test, without following the details

**AC1 — Report** [S]
- **Given** all stories of a feature are merged to staging
- **Then** the delivery manager reports to the user

**Decision (Q4):** a feature is what the user asks for: an MVP or an epic. The delivery manager reports when a feature is finished.

**AC2 — Report content** [D Q14]
- **Given** a feature report
- **Then** it says what was built, how to try it on staging, and what to check
- **And** it uses no deep technical terms

### FR-5.3 User problems become new work

Source: CHAT A9 — "At the end, you test the whole release. Problems you find become new issues". V-DARK Part 3.

- As the user
- I want each problem I find in a release to go back into the factory
- So that I only describe the problem, not drive the fix

**AC1 — Problem to issue** [D C8]
- **Given** the user finds a problem while testing a release
- **When** the user files it
- **Then** it becomes a new issue
- **And** the factory picks it up as new work

## F6 — Communication model

Terms: **Channel** = one file that holds one conversation (IDEA). **User question** = a question from the factory to the user, as a GitHub issue assigned to the user (C12).

### FR-6.1 Look in the documents first

Source: IDEA "Communication model" — "Agents need to try it best to find the answer for their concern/question in project spec, intent, prd, architecture, technical design, knowledge base."

- As the user
- I want agents to look for answers in my documents first
- So that I am asked only what is not written down

**AC1 — Search first** [S]
- **Given** an agent has a question
- **Then** it looks first in the spec, intent, PRD, architecture, technical design and knowledge base

**AC2 — Show where it looked** [P]
- **Given** an agent passes a question up
- **Then** the question says where it looked and what it found

### FR-6.2 Solve as a team; ask the user last

Source: IDEA "Communication model" — "working in team to solving complex problem … Only ask user when cannot found that answer in documents or team cannot decided."

- As the user
- I want agents to solve problems together and pick the best approach
- So that only real decisions reach me

**AC1 — Team first** [S]
- **Given** an answer is not in the documents
- **Then** the team works together to decide

**AC2 — Ask the user last** [S]
- **Given** the documents have no answer and the team cannot decide
- **Then** a question goes to the user

**Decision (Q16):** the delivery manager decides after the team talks. It asks the user only when the choice changes what the Blueprint means or is hard to undo.

### FR-6.3 Chain of who may ask

Source: IDEA "Communication model" — "Only leader, PO or higher level can ask user. Lower level report to their lead".

- As the user
- I want only senior agents to ask me
- So that questions are filtered before they reach me

**AC1 — Lower levels report up** [S]
- **Given** a lab agent has a question it cannot answer
- **Then** it reports to its delivery manager, not to the user

**AC2 — Senior roles ask** [S]
- **Given** a question must go to the user
- **Then** only a delivery manager, the PO agent, or a higher role asks it

**Decision (Q15):** the delivery manager, the review lead and higher agents (the operations director) may ask the user. Lab agents report to the delivery manager.

**Decision (Q15):** the PO agent and the Architect agent do not ask the user questions. They reach the user only through Blueprint PRs.

### FR-6.7 Help ladder

Source: CHAT C27 — "Follow heralic structure. When agent need help, it should ask in the lab general channel first, then factory leader, then leader escalate higher agents or user".

- As the user
- I want agents to get help from each other first, step by step up the hierarchy
- So that only problems the team truly cannot solve reach me

**AC1 — Lab first** [D C27]
- **Given** a lab agent needs help it cannot find in the documents
- **Then** it posts a help request in its lab's `general` channel

**AC2 — Then the delivery manager** [D C27]
- **Given** the lab gives no answer and no "wait" reply within 5 minutes
- **Then** the request moves up to the delivery manager

**AC3 — Delivery Manager escalates** [D C27]
- **Given** the delivery manager cannot solve it, or gives no answer and no "wait" reply within 5 minutes
- **Then** the delivery manager escalates to the right higher agent (PO, Architect, review lead, operations director) or to the user

**AC6 — Never silent** [D C28]
- **Given** a helper gets a help request
- **Then** it answers within 5 minutes, or replies within 5 minutes that it needs more time and how long
- **And** a request with no reply after 5 minutes moves up a step

**AC4 — No stronger-model retry step** [D C27]
- **Given** an agent is stuck
- **Then** it does not retry with a stronger model or higher effort instead of asking for help

**AC5 — Help request content** [P]
- **Given** a help request
- **Then** it says what is blocked, what was tried, where the agent looked, the options and a recommendation, with a status of open, answered or moved up

### FR-6.4 User questions on GitHub

Source: CHAT A13 — "github issues assign to user to make notification".

- As the user
- I want each question as a GitHub issue assigned to me
- So that GitHub notifies me and I answer in one place

**AC1 — Issue per question** [D C12]
- **Given** a question for the user
- **Then** it is a GitHub issue assigned to the user

**AC2 — Question content** [D Q18]
- **Given** a question for the user
- **Then** it has a plain-words question, short context, options, a recommended choice, a default, and a deadline

**AC3 — Only the user approves** [P]
- **Given** an agent says "the user said yes"
- **Then** it does not count; only the user's own written answer counts (RESEARCH)

**Decision (Q17):** the user is notified only when a decision is needed or a rescue is needed. There is no daily limit. Status updates do not notify the user.

**Decision (Q18):** each question has a recommended default and a deadline. After the deadline the factory uses the default only if the question marks it as safe. Else the story waits.

### FR-6.5 Transparent communication

Source: IDEA "Communication model" — "The communication need to transparant in commnication file, and github PR if decision related to github PR. Create github issue if needed".

- As the user
- I want every agent conversation written where I can read it
- So that I can trace any decision later

**AC1 — Channel files** [S]
- **Given** agents talk to each other
- **Then** the conversation is written in a channel file

**AC2 — PR decisions** [S]
- **Given** a decision is about a PR
- **Then** it is written in that PR

**AC3 — Issues** [S]
- **Given** a decision needs tracking
- **Then** a GitHub issue is created

**Decision (Q20):** one issue per story, per question to the user, per problem the user finds in a release, and per decision that must last beyond one PR.

**Decision (User, 2026-12-24):** a question about a PR is one comment on that PR, and the user answers there. An issue is only for a topic with no PR. The factory edits an open question while the user has not answered. The PR grade is a label on the PR: `gold`, `silver` or `bronze`.

**Technical (T3):** channel file format.

### FR-6.6 Plain words for the user

Source: IDEA "Communication model" — "the user never view the factory in detail. Therefore, when talk with user, agents need to not use deep technical term. Or explain detail if they need confirm technical things".

- As the user
- I want every message to me in plain words
- So that I can answer fast without the factory's details

**AC1 — No deep terms** [S]
- **Given** an agent writes to the user
- **Then** it uses no deep technical terms

**AC2 — Explain when needed** [S]
- **Given** the agent needs the user to confirm a technical point
- **Then** it explains the point in detail, in simple words

**Decision (Q19):** every text for the user, PRs included, starts with a plain summary. Technical detail sits below, optional to read.

**Decision (C20):** the user is a developer who reads code, but does not read the factory's code or the project code. Every message must be clear in under 30 seconds. Technical terms are fine. When a message is about code, it quotes the code inline (a short code block or the function); it never gives a file and line alone.

## F7 — Agent settings and memory

Terms: **Diary** = an agent's own memory folder (IDEA "Agent design"; meaning open, Q21). **Wiki** = shared memory in Karpathy wiki style (IDEA).

### FR-7.1 Settings per agent

Source: IDEA "Agent design" — "Each agent have specific config for model, effort and compact percent effecioncy for it."

- As the user
- I want each agent to have its own model, effort and compact setting
- So that each job uses the right strength and cost

**AC1 — Own settings** [S]
- **Given** an agent runs
- **Then** it uses its own model, effort and compact setting

**Technical (T4):** what "compact percent" means and where settings live.

### FR-7.2 Agent diary

Source: IDEA "Agent design" — "Each agent have a folder to story dairy, journal, decisions (Kind of small memory)".

- As the user
- I want each agent to keep its own small memory
- So that it learns and others can see why it acted

**AC1 — Diary folder** [S]
- **Given** an agent works
- **Then** it writes its journal and decisions to its own folder

**Decision (Q21):** one folder per agent, called the diary: a dated journal, a list of decisions with reasons, and lessons learned.

**Technical (T2):** where factory files live.

### FR-7.3 Lab channels and lab wiki

Source: IDEA "Lab design".

- As the user
- I want each lab to keep its talk and its shared memory in files
- So that the lab's work and reasons stay visible

**AC1 — Lab channels** [S]
- **Given** a lab
- **Then** it has a folder of channel files, one file per channel (for example general, dev1->dev2, dev1 -> validator)

**AC2 — Lab wiki** [S]
- **Given** a lab
- **Then** it has a Karpathy-style wiki: what it did, why, what it achieved, how, and which decisions it made

**AC3 — One wiki keeper** [P]
- **Given** a lab wiki
- **Then** only one agent writes it; others write in their diaries and the keeper moves content in (RESEARCH)

**Decision (C33):** every agent updates the wiki at its final save before a shutdown or restart. Agents outside the labs update their diary, memory and the wiki; lab agents update their diary and the lab wiki. The keeper (curator) keeps the wiki consistent instead of being its only writer.

**Technical (T5):** wiki structure and who writes it.

### FR-7.4 Factory channels and factory wiki

Source: IDEA "Factory design".

- As the user
- I want the factory to keep its own channels and shared memory
- So that lessons carry across labs and epics

**AC1 — Factory channels** [S]
- **Given** the factory
- **Then** it has a folder of channel files, one file per channel

**AC2 — Factory wiki** [S]
- **Given** the factory
- **Then** it has a Karpathy-style wiki: what was done, why, what was achieved, how, and which decisions were made

**Decision (Q22):** the factory wiki holds memory of the whole factory: decisions across labs, lessons, operations director findings.

### FR-7.5 Delivery Manager and review lead restart and handover before each epic

Source: CHAT C30 — "The leader agent need to restarted before each epic, before restart it need to write the thing need to carry on (handover) to the next session into the diary".

- As the user
- I want the delivery manager and the review lead to start fresh at each epic without losing what matters
- So that it works with a clean context and nothing important is dropped

**AC1 — Write the handover** [D C30]
- **Given** an epic is finished
- **When** the delivery manager is about to restart
- **Then** it writes a handover note in its diary with everything the next session must carry on

**AC2 — Restart before the next epic** [D C30]
- **Given** the handover note is written
- **Then** the delivery manager starts a new session before it assigns the first story of the next epic
- **And** the new session reads the handover note first

**Decision (C31):** the review lead follows the same rule as the delivery manager: it writes a handover note in its diary and restarts before each epic.

**AC3 — Handover content** [P]
- **Given** a handover note
- **Then** it lists stories still in progress, open help requests and user questions, decisions with reasons, lessons and risks, and where the next epic starts
- **And** the review lead's note lists PRs still in review with their cycle count, open threads, Silver PRs waiting for the user, repeated findings, agreed readings of the Blueprint, and risks

## F8 — Self-improvement

Terms: **Operations Director** = the highest agent; studies the factory and proposes changes (IDEA). **Proposal** = a suggested change to the factory or the Blueprint.

### FR-8.1 Daily review by the operations director

Source: IDEA "Imagination" — "looking at the operation history including the progress of feature, lower agents diary …, the metrics of product development. Analyze the efficiency of the factory". CHAT A10 — "Everyday".

- As the user
- I want the operations director to study how the factory works every day
- So that the factory gets better over time

**AC1 — Daily** [D C9]
- **Given** a day has passed
- **Then** the operations director runs

**AC2 — What it reads** [S]
- **Given** the operations director runs
- **Then** it reads the operation history, progress, the diaries of all agents, and development metrics
- **And** it analyzes the efficiency of the factory

### FR-8.2 Interview agents and research

Source: IDEA "Imagination" — "interview the other agents to understand what they need to do the job better … research the best practices people do on the internet and with it own opinion".

- As the user
- I want the operations director to ask agents what they need and to check outside best practice
- So that proposals come from evidence, not guesses

**AC1 — Interview** [S]
- **Given** the operations director runs
- **Then** it asks other agents what they need to do the job better

**AC2 — Research** [S]
- **Given** the operations director has findings
- **Then** it researches best practice on the internet and adds its own opinion
- **Given** any other agent needs an outside answer for its work
- **Then** it can research too; for bigger research in a lab, the delivery manager starts a research agent

**Decision (Q25):** interview questions and answers stay in a factory channel. The daily report has a short summary.

**Technical (T9):** how interviews work.

### FR-8.3 Proposals

Source: IDEA "Imagination" — "create the proposal for update the factory or improve the blueprint". CHAT A11 — "PO and architecture agent update blueprint by create PR for user". V-HARNESS.

- As the user
- I want changes to the factory and the Blueprint to come to me as proposals
- So that the factory never changes itself behind my back

**AC1 — Proposal** [S]
- **Given** the operations director finished its analysis
- **Then** it creates a proposal to update the factory or improve the Blueprint

**AC2 — Blueprint changes by PR** [D C10]
- **Given** the Blueprint must change
- **Then** the PO agent or Architect agent opens a PR, and its grade says who merges it (FR-4.5)
- **And** the operations director checks that the change does not conflict with the user's intent and direction
- **And** it shows the change as a summary with a diagram, on the PR and in the issue of that day

**AC3 — User approval** [D Q24]
- **Given** a proposal changes the budget, a setting, an agent permission or a workflow of the factory
- **Then** it applies only after the user merges it
- **Given** a proposal changes any other part of the factory
- **Then** it applies after a second agent approved it
- **And** one issue of that day, "Blueprint Changed", lists it for the user to review
- **And** it can be undone

**Decision (Q24, changed by the user on 2026-12-30):** the operations director may change the factory itself without the user, except the budget, the settings, the agent permissions and the workflows. A Blueprint change follows its PR grade, and the user sets who merges each grade. Every merged change can be undone.

**AC4 — Small with evidence** [P]
- **Given** a proposal
- **Then** each change in it is small, links its evidence, and names the measure it should improve (V-HARNESS, RESEARCH)

**Decision (Q23):** the operations director sends a Blueprint finding to the PO or Architect agent, and they open the PR. The operations director opens factory-change PRs itself.

## F9 — Progress on GitHub

Terms: **Progress board** = the GitHub project board for epics and stories (C12).

### FR-9.1 Plan and progress visible on GitHub

Source: CHAT A13 — "using .agents/skills/github-sync to sync epic, ticket, progress board to github. The project implement plan and progress need to visualize on github".

- As the user
- I want the plan and progress on a GitHub board
- So that I can see where things are without opening the factory

**AC1 — Sync** [D C12]
- **Given** the PO agent created or changed epics and stories
- **Then** they are synced to GitHub with `.agents/skills/github-sync`

**AC2 — Progress** [D C12]
- **Given** a story changes status
- **Then** the progress board on GitHub shows the new status

**Technical (T12):** when the board syncs. **Technical (T11):** how GitHub shows which agent did what.

## F10 — Term settings

### FR-10.1 Term sets

Source: CHAT C38 — "The factory need to have term setting. That allow user to setting their term if they want. Also create a term version using professional name to be use in enterprise environment. Each lab need to have a name also, the member of the labs need to difference for each lab".

- As the user
- I want to choose the names the factory shows
- So that I can use the Teyvat names at home and professional names at work

**AC1 — Choose a term set** [D C38]
- **Given** the factory has term sets
- **When** the user picks one in the settings
- **Then** agents, channels, reports and messages show the names from that term set

**AC2 — Enterprise term set** [D C38]
- **Given** the factory ships
- **Then** it has a Teyvat term set and an Enterprise term set with professional names

**AC3 — Own term set** [D C38]
- **Given** the user wants other names
- **Then** the user can create their own term set

**AC4 — Named labs, different members** [D C38]
- **Given** a term set
- **Then** each lab has its own name
- **And** no two labs share a member name

**Decision (C39):** the delivery manager generates the lab name and the member names each time it creates a lab, using a naming prompt stored in the term set. Generated names always differ.

**Decision (C40):** the delivery manager creates the labs with new names at the start of each epic, after its restart. A name is never reused in the same project; when the existing places and characters run out, the prompt invents new ones that fit the world of the term set.

**AC5 — Names never break history** [P]
- **Given** the user switches term sets
- **Then** stored records keep using fixed agent ids, so only the shown names change

## Milestones 2–8 — After MVP

F11–F17 come from CHAT-2, one feature per milestone, in the user's order (C42) ([sources/milestone-2-request.md](sources/milestone-2-request.md)). CHAT-2 gives one line per item and no AC. Tag **S** below = CHAT-2 text. Every other AC is a proposal **P**, linked to its open question.

## F11 — BMAD v7 support (Milestone 2)

Terms: **BMAD v7** = BMAD-METHOD 7.x (latest 7.2.1 on 2026-12-18). The MVP uses BMAD v6, 6.12.4 (C41).

### FR-11.1 Build from a BMAD v7 Blueprint

Source: CHAT-2 item 1 — "Support BMAD V7". BMAD-V7.

- As the user
- I want the factory to work with a Blueprint and a product made with BMAD v7
- So that I can plan with the current BMAD version

**AC1 — v7 Blueprint starts** [S]
- **Given** a product with BMAD v7 installed and a Blueprint made with BMAD v7
- **When** the user starts the factory
- **Then** the factory plans and builds from that Blueprint, as it does for v6

**AC2 — Version per product** [P Q29]
- **Given** a product setting that names BMAD v6 or v7
- **When** the factory starts
- **Then** it uses the skills and the ticket layout of that version
- **And** a new product defaults to v7

**AC3 — Missing BMAD skill** [P]
- **Given** the product lacks a BMAD skill that a role needs for the chosen version
- **When** the user starts the factory
- **Then** the factory does not start and names the skill and the install command

**Technical (T13):** v7 moves or retires skills the factory calls and changes the ticket layout.

## F12 — OpenCode support (Milestone 3)

Terms: **OpenCode** = an open-source coding agent tool, an alternative to Claude Code. **Agent tool** = Claude Code or OpenCode: the program each agent runs in.

### FR-12.1 Run the agents in OpenCode

Source: CHAT-2 item 2 — "Support OpenCode".

- As the user
- I want the agents to run in OpenCode instead of Claude Code
- So that I can use the agent tool and the models I choose

**AC1 — Agents run in OpenCode** [S]
- **Given** the user chose OpenCode as the agent tool
- **When** the factory starts
- **Then** every agent runs as an OpenCode session and does the same work as in Claude Code

**AC2 — One tool for the factory** [P Q30]
- **Given** the factory settings
- **Then** one setting picks the agent tool for the whole factory

**AC3 — Start from OpenCode** [P Q31]
- **Given** OpenCode is open in the product
- **When** the user asks OpenCode to start the factory
- **Then** the factory starts, as it does from Claude Code (C5)

**AC4 — Same rules in both tools** [P]
- **Given** an agent runs in OpenCode
- **Then** the same guards hold: protected files, holdout hiding, who may ask the user (NFR-4)
- **And** the budget counts the cost of OpenCode sessions (NFR-5.3)

**Technical (T14):** the factory depends on Claude Code-only parts.

**Technical (T21):** OpenCode cost must be measured for the budget.

## F13 — Linux support (Milestone 4)

### FR-13.1 Run the factory on Linux

Source: CHAT-2 item 3 — "Support Linux".

- As the user
- I want to run the factory on a Linux computer
- So that I am not tied to a Mac and can run it on a server

**AC1 — Factory runs on Linux** [S]
- **Given** a supported Linux computer with the required tools
- **When** the user installs and starts the factory
- **Then** the factory runs as it does on macOS, and keeps running after the user closes the terminal (Q1)

**AC2 — Supported Linux** [P Q33]
- **Then** Ubuntu 24.04 LTS and Debian 12, on x86-64 and arm64, with or without a desktop, are supported

**AC3 — View on Linux** [P Q32]
- **Given** the factory runs on Linux
- **When** the user wants to watch the agents
- **Then** a terminal can attach to the agents' sessions
- **And** from Milestone 7 the web UI (F16) also shows each agent's live screen

**Technical (T15):** the macOS-only parts need a Linux replacement.

## F14 — Slack and Telegram channels (Milestone 5)

Terms: **Chat channel** = a place outside GitHub where the factory talks with the user: Slack or Telegram.

### FR-14.1 Talk with the user in Slack or Telegram

Source: CHAT-2 item 4 — "Support difference communication channel than github such as Slack, telegram". C12.

- As the user
- I want the factory's questions and reports in Slack or Telegram
- So that I see them where I already talk, also on my phone

**AC1 — Message in the chat channel** [S]
- **Given** the user turned on Slack or Telegram
- **When** the factory must ask the user or report to the user
- **Then** the message arrives in that chat channel

**AC2 — Answer in the chat channel** [P Q34]
- **Given** a question in the chat channel
- **When** the user answers there
- **Then** the factory takes the answer as the user's own written answer (N5)
- **And** the GitHub issue shows the same question and answer, so GitHub stays the record

**AC3 — More than one channel** [P Q35]
- **Given** the user turned on more than one channel
- **Then** each message goes to every channel turned on, and the first answer counts

**AC4 — Same notification rule** [P Q36]
- **Then** only a decision, a rescue, a finished-feature report or a proposal notifies the user; status updates never do (Q17)

**Technical (T18):** chat channel connections and answer matching.

## F15 — Sandbox image (Milestone 6)

Terms: **Sandbox** = a closed box the factory runs in, so the agents cannot touch the rest of the computer. **Sandbox image** = the ready-made Linux Docker image the factory ships for it.

### FR-15.1 Run the factory in the sandbox image

Source: CHAT-2 item 5 — "Support run in sandbox, provided the sandbox docker image (Linux)". PRD NFR-2: "Post-MVP, the whole Factory runs inside a VM or Linux container, which is the isolation boundary."

- As the user
- I want to run the factory inside a sandbox image the factory provides
- So that the agents cannot harm my computer or read files outside the product

**AC1 — Factory provides the image** [S]
- **Given** a factory release
- **Then** a sandbox image of the same version is published for the user to run

**AC2 — Whole factory in one sandbox** [P Q37]
- **Given** the user starts the sandbox image on a product
- **Then** the runner and all agents run inside that one sandbox
- **And** the agents can reach only the product, GitHub, the model provider and the chat channels

**AC3 — Add tools** [P Q38]
- **Given** the product needs a tool the image does not have
- **When** the user builds an own image on top of the factory image
- **Then** the agents can use that tool

**AC4 — Sandbox is optional** [P Q39]
- **Then** the user may still run the factory without the sandbox, on macOS or Linux

**AC5 — Holdouts blocked by the sandbox** [P Q47]
- **Given** the factory runs in the sandbox
- **Then** the dev agent cannot read holdout scenarios by any means, shell commands included (NFR-4.4)

**Technical (T16):** secrets and login inside the sandbox.

**Technical (T17):** image contents and release.

## F16 — Web UI to manage the factory (Milestone 7)

### FR-16.1 Manage the factory from a browser

Source: CHAT-2 item 6 — "Add web UI for manage factory". PRD §5: "No custom web UI; GitHub and Claude Code are the only surfaces."

- As the user
- I want a web page that shows and controls the factory
- So that I can manage it without terminal commands, also when it runs on Linux or in the sandbox

**AC1 — See the factory** [S]
- **Given** the factory runs
- **When** the user opens the web UI
- **Then** it shows what runs, what it costs today, and what needs the user, with the same facts as `celestia status`

**AC2 — Control and answer** [P Q40]
- **Given** the web UI is open
- **Then** the user can start, pause, resume and stop the factory, answer questions, see each agent's live screen, and read the records

**AC3 — Settings by PR** [P Q40, Q44]
- **Given** the user changes a setting in the web UI
- **Then** the change goes out as a PR the user merges; nothing applies before the merge (Q24)

**AC4 — Who can open it** [P Q41]
- **Then** the web UI opens only on the same computer and only after a login; the factory has one user (C4)

**Technical (T19):** web UI delivery and access.

## F17 — Dynamic workflow and gates (Milestone 8)

Terms: **Workflow** = the steps a story goes through, for example plan, code, test, app validation, review. **Gate** = a point where the work waits for an approval, by the user or by a rule.

### FR-17.1 Change the workflow and the gates

Source: CHAT-2 item 7 — "Allow dynamic config workflow, gate for factory".

- As the user
- I want to change the factory's steps and gates per product
- So that the factory fits how each product must be built and checked

**AC1 — Change by config** [S]
- **Given** a product
- **When** the user changes its workflow or gate config
- **Then** the factory follows the new config for the next story

**AC2 — What can change** [P Q42]
- **Then** the user can add, remove and reorder story steps, choose which gates wait for the user, and set the numbers: cycle cap (now 5, FR-4.3), help-step time (now 5 minutes, FR-6.7) and PR grade rules (FR-4.5)

**AC3 — Fixed safety rules** [P Q43]
- **Given** a config that turns off a fixed safety rule
- **When** the factory reads it
- **Then** the factory refuses the config and names the rule
- **And** the fixed rules are: no agent merges into main, the dev agent never sees holdout scenarios, the Blueprint and factory rules change only by the user's merge, the daily budget stop

**AC4 — Change by the user's merge** [P Q44]
- **Given** a config change
- **Then** it applies only after the user merges its PR, and it can be undone (Q24)

**Technical (T20):** config form and check.

## Not built

| Source | Title | Reason |
| --- | --- | --- |
| V-ORG | Agent and skill registry, readiness scorecard, context lake | Built for many teams and repos; this factory has one user (C4). Background only. |
| V-DARK | Production deploy step | Out of scope (C14). |
