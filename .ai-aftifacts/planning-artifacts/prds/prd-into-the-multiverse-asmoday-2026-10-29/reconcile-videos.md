# Input Reconciliation: Video Summaries vs PRD and Addendum

Date: 2026-10-29. Checked: `prd.md`, `addendum.md` (this folder) against the five video summaries under `_input/videos/`. User decisions in `intent/ai-software-factory/memlog.md` (C1–C17, Q1–Q28) override the videos; differences the User chose on purpose are listed in §4 and not flagged as gaps.

Video keys: **V-FOCUS** (AI Makes Us WAY Faster but Fries Our Focus), **V-HARNESS** (Let Your AI Agent Do ITS OWN Harness Engineering), **V-DARK** (My AI Dark Factory Dream Is Dead), **V-ORG** (Run Your AI Software Factory Like a Real Engineering Org), **V-SKILL** (The Most Valuable Skill to Learn in the Age of AI).

## 1. Summary of gaps

| # | Idea | Video | Status | Priority | Suggested home |
|---|---|---|---|---|---|
| G1 | The app must be runnable and checkable by agents (validation environment) | V-SKILL, V-ORG, V-FOCUS | Missing in PRD; scorecard parked in addendum H; addendum A notes the need | High | PRD FR-1 start check + FR-4 first Story |
| G2 | Lessons only from fixes a person (or hard evidence) confirmed | V-HARNESS | Missing | High | PRD FR-21 / FR-22 AC |
| G3 | Protected Files must cover CI, tests and permission settings, and be enforced by mechanism, not prompts | V-DARK, V-ORG, V-HARNESS, V-FOCUS | Partly (Glossary "Protected Files", NFR-2) | High | PRD NFR-2 + Glossary |
| G4 | Periodic cross-Lab check: stuck Stories, stale claims, changed dependencies, red Staging Branch | V-DARK, V-ORG | Missing | High | PRD new FR in §4.3 (Leader) |
| G5 | Route simple vs complex work; small fixes take a light path | V-DARK | Missing | Medium | Addendum (architecture) + FR-8 note |
| G6 | Surface unknown unknowns and state what was understood before building (grill-me analog at the split) | V-SKILL, V-FOCUS | Partly (Vision promises it; no FR; Blueprint creation is a Non-Goal) | Medium | PRD FR-5 AC |
| G7 | Check a Proposal on held-out cases before asking the User | V-HARNESS | Addendum F only; FR-25 checks only after merge | Medium | PRD FR-25 AC or explicit addendum decision |
| G8 | Trust ladder / human-in-the-loop toggles per gate | V-SKILL, V-DARK | Partly (§6.2 grows Lab count only) | Medium | PRD FR-5 or new FR in §4.1 |
| G9 | Merge only the exact reviewed code; merge gate needs CI + app check + review | V-DARK, V-ORG | Partly (FR-12 needs approval + CI) | Medium | PRD FR-12 AC |
| G10 | Shared domain language from the Blueprint used in code, UI and Stories | V-SKILL | Missing (PRD Glossary governs the PRD only) | Low–Medium | PRD FR-9 AC + Factory Wiki |
| G11 | Release size: one release = an epic of about 10–20 tickets; explicit "must never become" list | V-DARK | Partly (Feature = MVP or Epic; no size check; no out-of-scope check) | Low–Medium | PRD FR-1 / FR-4 AC |
| G12 | Code health over time ("code is the environment"; spec-driven work decayed) | V-SKILL, V-DARK | Partly (NFR-5 per PR; no trend metric) | Low–Medium | PRD §7 secondary metric + FR-23 |
| G13 | Ideas not relevant to one user, not yet listed in addendum H | V-ORG, V-HARNESS | Missing from H | Low | Addendum H |

## 2. Gap details

### G1. Validation environment: the app must be runnable and checkable by agents

- **Ideas:**
  - V-SKILL: "Biggest gain example: he made his video editor (OBS dependency, complex setup) runnable by the agent in a browser, with click-through and screenshots. That change improved quality so much he thinks Opus 4.5 with that setup would match today's results."
  - V-SKILL: "A good environment raises the floor more than a better model does." / "Garbage environment in, garbage out."
  - V-ORG: readiness scorecard "is this repo ready for factory autonomy?" (Bronze: owner, README, .gitignore; Silver: PR template, CODEOWNERS, CI; Gold: CI passing on main). "Repos not at Gold get a checklist to fix before turning autonomy on."
  - V-FOCUS: "Encode how you work and validate: rules, skills, workflows, checks the agent must pass." / "Generic goal modes are insufficient because validation is specific to each person's work."
- **Status:** Missing in the PRD. FR-1 checks only that four documents exist. FR-8 and FR-9 assume the App Validator can "use the app like a user" and run Holdout Scenarios, and FR-12 assumes CI exists, but nothing makes sure the app can be started, seeded, driven in a browser and screenshotted by an Agent. Addendum A notes Factory Missions "needs a repo where the app can be exercised by script"; addendum G mentions the browser-runnable app; addendum H parks only the scorecard ("Could become a start check in FR-1").
- **Why it matters here:** The App Validator, Holdout Scenarios and SM-2 all depend on it. For a greenfield Blueprint there is no app at start, so the first Stories must build the validation environment.
- **Suggested home:** PRD.
  - FR-1 AC: the Factory checks that the repo has a CI workflow, one command to start the app, and a way for an Agent to drive it (for example a browser tool). If missing, it tells the User in plain words and offers a setup Epic.
  - FR-4 AC: for a new project, the PO Agent's first Stories set up CI, the start command and the App Validator's tools before any feature Story.
  - Move the readiness scorecard out of addendum H as a small fixed checklist (not the Bronze/Silver/Gold platform).

### G2. Lessons only from confirmed fixes

- **Idea:** V-HARNESS diagram rule: "only learns from fixes a person confirmed." Key takeaway 3: "Store confirmed fixes as retrievable lessons."
- **Status:** Missing. FR-21 lets every Agent write "lessons learned". FR-22 has the Curator promote Diary content to the Wiki, but there is no rule about what counts as a confirmed lesson. Vision says Agents "find answers in the Blueprint and the Wikis first", so a wrong lesson promoted to the Factory Wiki spreads to every Lab.
- **Suggested home:** PRD FR-22 AC: the Curator promotes a lesson only when it is backed by evidence: a User Decision Record, a User-filed issue, or a merged PR whose fix passed CI, App Validator and Supervisor. Other lessons stay in the Diary marked unconfirmed. The Wiki page links the evidence. (In this Factory, "a person confirmed" can mean the User, or hard checks the User set up; this keeps User interruptions low.)

### G3. Protected Files scope and enforcement

- **Ideas:**
  - V-DARK: "Protected context: `mission.md` / `engineering.md` (out-of-scope items, high-level direction) plus global rules. The factory must never edit these, so it cannot change its own permissions or behavior." Loop rule: "protected files off limits".
  - V-ORG closing: the dark factory "could adjust its own CI and harness". Scorecards are "Hard rules, not prompts".
  - V-HARNESS: "Hooks (guarantees)" as a harness primitive.
  - V-FOCUS sponsor idea: limits "enforced on the card, not in prompts."
- **Status:** Partly. Glossary "Protected Files" = Blueprint, Factory rules, Agent Profiles, skills. NFR-2 forbids writes to `main`, Protected Files, secrets. Not covered: (a) CI workflow files, test files used as gates, and Claude Code permission/hook settings; (b) how the rule is enforced. NFR-5 itself says "agents are trained to pass tests", so a Dev Agent that weakens a test or a CI step is a real risk.
- **Suggested home:** PRD.
  - Glossary "Protected Files": add CI workflows, Claude Code settings/hooks/permissions, and Holdout Scenario storage.
  - NFR-2 AC: protection and the budget stop (NFR-3) are enforced by tool permissions, hooks or branch rules, not only by instructions. A Dev Agent change that deletes or weakens an existing test is flagged to the Supervisor.

### G4. Periodic cross-Lab check (manager agent)

- **Ideas:**
  - V-DARK: "Manager agent (newest addition): runs every 2–3 hours, looks across all laps, realigns issues when dependencies change, finishes stuck workflows, and alerts the human when needed."
  - V-ORG: "Scorecard to fix": deliberately broken CI drops the repo a level, an issue is filed, "next factory lap fixes it → CI green". "Self-repair with a fast human approval."
- **Status:** Missing. The Leader "runs all Labs" (decided: one Leader), but no FR covers a periodic sweep. FR-2 covers crash resume; FR-8 `[ASSUMPTION]` covers a Lab that fails its own loop. Not covered: a Lab session that hangs or dies silently, a Story claim that is never released, dependencies that change after a Blueprint Change PR or a new feedback Story, and a Staging Branch whose CI goes red after two separately green PRs merge. Addendum C notes stale Channel status but only for Channels.
- **Suggested home:** PRD new FR in §4.3, owned by the Leader (fits the one-Leader decision): on a schedule, the Leader checks all open Stories for no progress, stale claims and changed dependencies, and checks Staging Branch CI. A red Staging Branch stops new merges and becomes a top-priority fix Story. It escalates only when it cannot fix the problem (fits the "notify only for decision or rescue" decision).

### G5. Route simple vs complex work

- **Idea:** V-DARK loop: "Route: Simple → 'Ship Simple' (small changes, fixes to open PRs); complex → 'Ship' (full pipeline)." "Failures in validation or review go back 'with evidence, fixed on a later lap' through the simple workflow." Takeaway 4: "Route issues by complexity."
- **Status:** Missing. FR-8 has one loop for every Story; a Review Cycle sends work "back to the start of the Lab loop" (decided, C16). The decision fixes where the work goes; it does not decide how heavy the path is.
- **Suggested home:** Addendum (architecture): the Leader tags each Story or fix plan as simple or full; a simple path may skip re-planning but never skips App Validator or Supervisor. Add one line to FR-8 so the PRD allows it. Ties to cost (NFR-3, SM-6).

### G6. State what was understood and surface unknown unknowns before building

- **Ideas:**
  - V-SKILL: "`grill-me` skill ... pulls out context and surfaces unknown unknowns (security, deployment, etc.). Without it, the agent makes things up or assumes unmentioned things are unimportant."
  - V-FOCUS: "Define intent up front; let the agent question you until the plan is agreed."
- **Status:** Partly. Grilling during planning is deliberately out: Non-Goal "The Factory does not create the Blueprint. Planning stays with the User and BMAD" (C14). But Vision promises "it states what it understood", and no FR delivers that. FR-5 asks the User to approve the split, not a statement of understanding or a list of gaps. FR-26 handles gaps only when Agents hit them, which is later and per Story.
- **Suggested home:** PRD FR-5 AC: with the split, the PO Agent gives a plain-words "what we understood" summary and one batched list of gaps it found (for example security, deployment, error handling, data), each with a recommendation. Gaps that change the Blueprint go through Blueprint Change PRs (FR-26).

### G7. Evaluate a Proposal on held-out cases before the User decides

- **Idea:** V-HARNESS: "Scoreboard of 14 held-out tickets, never seen during learning, graded by code." Takeaway 6: "Evaluate on held-out cases scored by code, not by eye."
- **Status:** Addendum F only ("Check Proposals against held-out scenarios before asking the User"). FR-25 asks for "expected effect on a metric" and checks the metric after merge. Note: Holdout Scenarios in the PRD are product checks; a Proposal changes the Factory, so it needs a different held-out set (for example replaying a few past Stories).
- **Suggested home:** Either a PRD FR-25 AC ("where possible, the Proposal shows its result on a small fixed set of past Stories"), or an explicit addendum H line that v1 relies on after-merge metrics plus rollback. Decide one way; today it sits only as research.

### G8. Trust ladder: gates the User can tighten or loosen

- **Ideas:**
  - V-SKILL: "'Trust ladder' ... Learn the brake before the accelerator: don't trust blindly, or you burn rate limits and get output you did not want." "Watch the agent like a hawk. Then add a second agent."
  - V-DARK: "Human-in-the-loop toggles: approve the split or not, review PRs before merge or not. Strict for compliance work; loose for a bug backlog."
- **Status:** Partly. §6.2 grows the number of Labs after the first Feature passes (a ladder for parallelism). FR-2 gives pause (the brake). Gates are fixed: split approval always on, PR review by the User always off.
- **Suggested home:** PRD new AC in FR-5 or §4.1: the User can turn on "User reviews each PR before Staging merge" per Epic (default off), so the first Feature can run strict. Optional for v1; if not wanted, add to addendum H.

### G9. Merge only the reviewed code, only when all gates pass

- **Ideas:** V-DARK loop rule for Merge: "CI green; only the reviewed code." V-ORG Merge gate: "Merges only when CI + app check + review pass."
- **Status:** Partly. FR-12: "An approved PR with green CI merges". It does not require that the App Validator and Holdout results passed on the same commit, or that no commit landed after the Supervisor approved.
- **Suggested home:** PRD FR-12 AC: merge only the commit the Supervisor approved; any later push needs a new App Validator run and Supervisor review.

### G10. Shared domain language

- **Idea:** V-SKILL: "Domain-driven design (DDD) / ubiquitous language: one set of terms ('order') used the same way in code, database, UI, client talks, and user talk. Precise shared language aligns what they want with what you build." `grill-with-docs` builds it as you go.
- **Status:** Missing for the product. The PRD Glossary (§3) governs only the PRD's own terms. Nothing asks Agents to use the Blueprint's domain terms in Stories, code names and UI text, or to keep a project glossary.
- **Suggested home:** PRD FR-9 AC: the Supervisor flags names in code or UI that differ from the Blueprint's terms. Factory Wiki (FR-22) keeps a domain glossary page curated from the Blueprint.

### G11. Release size and the "must never become" list

- **Ideas:** V-DARK: "Scope rule of thumb: an epic that splits into 10–20 tickets." "Write two things before any code: The next release: what it does, and what it must never become (explicit out-of-scope list)." Dark factory fails partly because input is "one high-level document for the whole app".
- **Status:** Partly. Decided: one Blueprint covers the whole project (C6) and Feature = MVP or Epic (Q4); Release = one Feature. No size check, so an MVP Feature could become a very large Release for the User to test. FR-1 does not check for an out-of-scope list; FR-10 lets the Leader contest out-of-scope comments, but nothing makes the Supervisor flag scope creep by the Lab.
- **Suggested home:** PRD FR-4 AC: if a Feature splits into more than about 20 Stories, the PO Agent proposes smaller Releases at split approval. FR-1: warn once if the Blueprint has no out-of-scope list. FR-9: Supervisor flags work outside the Story's scope.

### G12. Code health over time

- **Ideas:** V-SKILL war story: spec-driven development "Result over months: code got worse and worse, and agent output got worse." "Code is the environment the agent operates in." V-DARK: "agents sprawl"; V-SKILL: agents "are bad at long-term codebase thinking now."
- **Status:** Partly. NFR-5 makes the Supervisor check maintainability per PR. No metric tracks code health across Features, and the Factory is Blueprint-driven, which is close to the spec-driven setup that decayed.
- **Suggested home:** PRD §7 secondary metric (for example lint/type errors, test coverage, largest files, duplication trend per Feature), read by the Administrator in FR-23.

### G13. Ideas to add to addendum H as deliberately out

Not relevant for one user and one Factory, but not yet listed:
- Skill and agent registry with owners and drift detection across factories (V-ORG). Protected Files plus User-merged PRs cover versioning for one Factory.
- Per-user memory isolation and anonymized shared memory (V-HARNESS). One User.
- Cheap subagent that digests long logs before the main agent reads them (V-HARNESS). Can go to addendum G as a cost tactic.

## 3. Covered (no action)

| Idea (video) | Where |
|---|---|
| Problem: switching, waiting, watching; autonomy over parallelism (V-FOCUS) | Vision §1, JTBD §2.1, UJ-2 |
| Plan outside the factory; human at planning and staging (V-DARK) | Non-Goals §5, FR-1, FR-12, FR-13 |
| Holdout scenarios hidden from the builder (V-DARK) | Glossary, FR-9, addendum; T6 open |
| Split into issues with dependencies and acceptance criteria (V-DARK) | FR-4, FR-6 |
| One issue per lap, claim so parallel laps skip it (V-DARK) | FR-7 |
| App validation as a user (V-DARK, V-ORG) | FR-8, Glossary "App Validator" |
| Separate review agent checking simplicity and maintainability (V-DARK, V-SKILL) | FR-9, NFR-5, addendum E |
| "3 tries, then ask me" at Pick (V-DARK) | FR-8 `[ASSUMPTION]` |
| Staging branch, human tests the whole release, issues fed back (V-DARK, V-ORG) | FR-12 – FR-14, UJ-3 |
| Model per role, effort level, cost (V-DARK, V-SKILL, V-HARNESS) | FR-3, NFR-3, SM-6, addendum G, Open Question 5 |
| Surface uncertainty and escalate instead of guessing (V-HARNESS) | FR-15 – FR-17, SM-C2 |
| Proposed harness diffs from history; human Apply; versioned; rollback (V-HARNESS) | FR-23 – FR-25, addendum F |
| Retrieve lessons selectively, not dumped into context (V-HARNESS) | FR-22 (index, topic pages), addendum D |
| Clear written reports on changes (V-SKILL) | FR-8 (PR states what and why), FR-20 |
| Learn from primary sources (V-SKILL) | §4.8 (Administrator researches best practice) |
| Agent identity (V-ORG) | Addendum H, T11 |
| Context lake, scorecard platform, payment-card guardrails (V-ORG, V-FOCUS) | Addendum H |
| Ratchet: don't just add sessions (V-FOCUS) | §6.2 (add Labs only after first Feature passes), SM-1 |

## 4. Differences the User decided on purpose (not gaps)

| Video idea | User decision |
|---|---|
| "2 send-backs max" (V-DARK) | 3 Review Cycles, then rescue (IDEA, C16, FR-11) |
| Send-back fixed "on a later lap through the simple workflow" (V-DARK) | Review Cycle sends work back to the start of the Lab loop (C16). G5 asks only about the weight of that path. |
| Manager agent as a separate role (V-DARK) | One Leader for the whole Factory (Q6). G4 places the sweep inside the Leader. |
| Separate Builder, App validator, Reviewer, Merge gate roles (V-ORG) | Lab = Dev Agent + App Validator (Q7); Supervisor reviews |
| Decisions "batched", "I check when I choose" (V-FOCUS) | Notify only when a decision or rescue is needed, no daily limit (Q17, FR-17). Note: Vision §1 still says "in batches, on the User's schedule"; consider aligning that wording with FR-17. |
| Release = small epic of 10–20 tickets (V-DARK) | Blueprint covers the whole project; Feature = MVP or Epic (C6, Q4). G11 asks only for a size warning. |
| Grill the user during planning (V-SKILL, V-FOCUS) | Factory does not create the Blueprint (C14). G6 asks only for a read-back at the split. |
| Optional split approval (V-DARK toggles) | User approves the first split; a new Epic needs approval (Q3) |
