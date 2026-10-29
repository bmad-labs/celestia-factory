# PRD Quality Review — AI Software Factory

Calibration: this is a personal, single-user, hobby-stakes PRD written on the fast path. It sits at the top of a chain: architecture, technical design and epics will be built from it. The user accepted a length beyond 2–3 pages. I checked consistency against the intent set at `.ai-aftifacts/planning-artifacts/intent/ai-software-factory/` (memlog Q1–Q28, C1–C17; confirm-tech T1–T12; nfr.md).

## Overall verdict

This is a good PRD with a real thesis. The User gets focus back by handing a clear Blueprint to an autonomous but gated Factory. The vision is specific, the glossary is disciplined, the non-goals are honest, the counter-metrics are present, and nearly every intent decision (C17, Q1–Q28) is carried over correctly. The main risk is the failure paths. A Factory whose promise is "runs alone, asks only when needed" leaves several of its "what happens when it goes wrong" paths without an end state:
- the stuck Lab (FR-8)
- the contested comment (FR-10)
- budget overrun (NFR-3)
- a Blueprint change merged mid-flight (FR-26)

The hidden-Holdout promise also contradicts the PRD's own definition of the Blueprint that every Agent is told to read first. Architecture will hit both problems immediately.

## Decision-readiness — adequate

Decisions are stated as decisions, not "considerations". The closing paragraph of §10 lists every intent ruling, and §5 names the main trade-off outright: "Not a 'dark factory': human gates at split approval, Escalations, Release testing and Proposals stay." Rules where a pushback is likely are answered in place: "No daily limit" (FR-17), the safe-default rule for timeouts, and agent-relayed approval not counting (FR-18). Compared with the intent set, the PRD is faithful on Q1, Q3–Q11, Q13–Q28.

Two places soften decisions or leave them unfinished:
- The Vision still describes an older, rejected notification model.
- FR-26 creates Blueprint changes without saying what they do to work already planned.

§9 Open Questions mixes technical items into a business document and leaves out the one technical item that a PRD promise depends on.

### Findings
- **[medium]** Vision promises batching that FR-17 rejects (§1 para 3 vs FR-17, UJ-2). §1 says the Factory "asks the User in plain words, in batches, on the User's schedule". In intent Q17 the User rejected the batching proposal ("at most two notifications a day") and chose "When need decision or need to recuse". FR-17 follows that answer: "No daily limit". An architect reading the Vision first could build a batching or digest mechanism the User declined. *Fix:* replace "in batches, on the User's schedule" with "only when a decision or a rescue is needed".
- **[medium]** A merged Blueprint Change PR has no downstream consequence (FR-26, FR-5). FR-26 says blocked work waits, but not what happens after the User merges. Who re-splits: the PO Agent? Do in-flight Stories that the change affects get re-planned or cancelled? Does a change that adds scope count as a "new Epic" that needs approval under FR-5? *Fix:* add one bullet to FR-26 such as "After the User merges, the PO Agent updates affected Stories; any new Epic goes through FR-5 approval; affected in-flight Stories return to planning."
- **[low]** §9 holds architecture items and leaves out the one that blocks this PRD (§9 items 1, 3). Item 1 (state location) and item 3 (runtime) duplicate confirm-tech T2 and T1. Item 3 is half-answered inline ("decided: it must"). T6 (where Holdout Scenarios live so the Dev Agent cannot read them) is flagged in intent as architecture-blocking and underwrites FR-9, but it is not listed. Item 5 (a different model for the Supervisor) is a real and useful open question. *Fix:* point §9 at confirm-tech T1/T2/T6 as "open, architecture" and keep only the business-relevant items (2, 4, 5) as open questions.

## Substance over theater — strong

There is no persona theater: one User, four UJs, each with the protagonist named. The Vision could not be swapped into another PRD. It is built on the specific pain from V-FOCUS ("Output went up, but focus went down… More sessions only add more switching") and the specific bet from V-SKILL. The JTBD lines each map to features: Trust maps to FR-9/FR-19 and Growth to FR-23–FR-25. The NFRs mostly carry product-specific rules, not boilerplate: NFR-3 has a 90 % budget rule and NFR-2 names `main`, Protected Files and secrets. The addendum is earned content (the agent-team nesting limit, the ACE shrinkage finding), not padding.

### Findings
- **[low]** NFR-5 is a mandate with a reason but no bar (§8 NFR-5). "The Supervisor checks simplicity and maintainability" gives no observable criterion. *Fix:* name one or two things the Supervisor checks, such as "flags duplicated logic, functions over N lines, new dependencies not in the architecture", or point to a Blueprint section that defines the standard.

## Strategic coherence — adequate

The thesis is clear: spend the User's focus on one Blueprint, let a gated agent org build it, and treat communication as the core skill. Features follow that arc: plan (4.2), build (4.3), review (4.4), release (4.5), communicate (4.6), remember (4.7), improve (4.8). The metrics validate the thesis rather than activity. SM-1 measures interruptions, SM-2 accuracy against the Blueprint, and SM-3 quality. SM-C1 explicitly demotes PR count and speed. Counter-metrics exist and are paired. Gaps:
- One of the Vision's three communication behaviors has no requirement.
- The primary metric is ambiguous about what counts.
- The "MVP" is effectively the whole system.

### Findings
- **[medium]** "States what it understood" has no FR (§1 para 3). The Vision lists three communication behaviors. "Records every decision" is covered by FR-19 and NFR-1, and "asks the User in plain words" by FR-17 and FR-20. "It states what it understood" appears nowhere in §4 or §8. The intent carries it (nfr.md NFR-1.3: "agents state what they understood before they build, and record why they chose an approach"), and so do NFR-3.2 (User priorities written where all agents read them) and NFR-3.3 (shared terms). This is the most V-SKILL-specific part of the thesis, and it would be lost downstream. *Fix:* add a bullet to FR-8 ("Before coding, the Dev Agent writes its understanding of the Story in the Diary or PR; the Supervisor checks it against the Blueprint") or add a cross-cutting NFR.
- **[medium]** SM-1 does not say which User touchpoints count (§7 SM-1). "Escalations plus other messages that need the User" is ambiguous. Do daily Proposal PRs (UJ-4: "Once a day, the Administrator opens a small PR") count? Do Release reports (FR-13), split approvals (FR-5) or Blueprint Change PRs (FR-26) count? Daily Proposals alone could use 7 of the 10 weekly interruptions, so the target either fails by design or means something narrower than written. *Fix:* list exactly what counts. A natural cut is "Escalations + Blueprint Change PRs", with Proposals and Release reports tracked separately as scheduled touchpoints.
- **[medium]** The MVP does not narrow anything (§6.1). §6.1 includes FR-1 through FR-26 except FR-24, plus "one or two Labs". It does not name the MVP's kind or a build order. For one person building a multi-agent system, the epics step needs to know what thin slice proves the thesis first, for example Start → Split → one Lab → Supervisor → Staging → Release report → Escalation, before Wikis and the Administrator. *Fix:* add a short "build order" or "first slice" line that names which FRs prove "focus returned" and which come after, or say explicitly that all of §6.1 must ship together and why.

## Done-ness clarity — thin

On the happy path, most FRs carry testable consequences. Examples: "if any is missing … does not start" (FR-1), "Every Story traces to a Blueprint section" (FR-4), "No Lab starts before it exists" (FR-5), "Every comment cites the Blueprint section or Holdout Scenario" (FR-9), "No Agent can push to or merge into `main`" (FR-12). The weakness is in the failure paths and access rules, and for an autonomous Factory those decide whether it really runs alone. Two of them have no end state, and one access rule contradicts the glossary. Several key terms in otherwise good FRs are undefined.

### Findings
- **[high]** Holdout Scenarios are part of the Blueprint every Agent reads first, yet the Dev Agent must never see them (§3 Blueprint, §4.6, FR-15 vs FR-9; Supervisor access unclear).
  - The Glossary defines Blueprint as "intent, PRD, spec, architecture, technical design, plus Holdout Scenarios".
  - §4.6 says "Agents look for answers first in the Blueprint".
  - FR-9 says "The Dev Agent never sees Holdout Scenario content".

  As written, the Dev Agent is told to read a document set that includes what it must not see. The Supervisor is also contradictory. FR-9 and the Glossary say it checks "against … the Holdout Scenarios" and cites them, but §4.4 and FR-9 bullet 2 say it "sees the results" (intent Q28; T6 proposes "The supervisor gets the results, not the scenarios"). *Fix:* state the access rule as a requirement. "Holdout Scenarios are stored apart from the rest of the Blueprint. Only the App Validator can read their content; the Supervisor receives pass/fail results with scenario IDs; the Dev Agent has no read path." Then adjust the Glossary Supervisor entry and FR-9's citation bullet ("cites … the Holdout Scenario ID").
- **[high]** Two failure paths have no end state (FR-8 last bullet, FR-10).
  - FR-8: "After a set number of failed loops, the Lab reports to its Leader". The bullet gives no number, and it does not say what the Leader then does: replan, reassign, Escalate, or abandon. It also does not say whether this counts toward the three-Review-Cycle cap in FR-11. Sources disagree on the number (V-DARK uses 3 tries; `bmad-build-auto` stops after 5 rounds).
  - FR-10: the Leader can "contest a comment as out of scope", but nothing says who settles a contest. Does the comment stand, or does the Leader overrule? Does a contested round count as a Review Cycle?

  Either gap can produce a Story that loops or stalls without ever reaching the rescue Escalation, which breaks UJ-2. *Fix:* set a default number (for example 3, adjustable through an Agent Profile). Add "then the Leader replans once; if it fails again, rescue Escalation per FR-11". Add to FR-10: "a contested comment is settled by the Leader, recorded in the PR; if the Supervisor still blocks, it counts as a Review Cycle."
- **[medium]** NFR-2 forbids what FR-25 and FR-26 require (§8 NFR-2 vs FR-25, FR-26, §3 Protected Files). "No Agent writes to … Protected Files" taken literally blocks Proposal PRs (which change "Factory rules, Agent Profiles or skills") and Blueprint Change PRs. The §3 definition is correct ("changes them only through a PR the User merges"), but NFR-2 is the line an architect will turn into a file-permission rule. *Fix:* reword to "No Agent changes Protected Files on the Staging Branch or `main`; changes go only through PRs the User merges."
- **[medium]** Undefined key terms inside otherwise testable FRs (FR-2, FR-6, FR-17).
  - FR-2: "Pause lets running Stories reach a safe stop". What is a safe stop: end of the current loop step, PR opened, or committed work?
  - FR-6: "the board status matches the Factory's own state within one loop". Which loop? The runner loop, the Lab loop, or a time bound? "Loop" is not in the Glossary.
  - FR-17: "a deadline". Who sets it, and is there a default length?

  *Fix:* define "safe stop" (for example "work committed to the Story branch and Diary updated"). Replace "within one loop" with a time bound or a defined event. Add "the raising Agent sets the deadline; default N days."
- **[medium]** SM-2 does not say how it is measured (§7 SM-2). "Share of Story acceptance criteria and Holdout Scenarios that pass at Release testing" needs a measurer. Does the User check every acceptance criterion while "using the app like a customer" (UJ-3)? Or does the App Validator re-run everything on the Staging Branch? *Fix:* state that the App Validator re-runs all of the Feature's acceptance criteria and Holdout Scenarios on the Staging Branch at Release, and that issues the User files count as failures.
- **[medium]** Budget behavior is incomplete (§8 NFR-3). "At 90 % … starts no new Story and tells the User". It does not say whether that message is an Escalation that notifies the User (FR-17 allows notification only for "a decision or a rescue"). It also does not say what happens to running Stories at 100 %: do they finish over budget or stop at a safe point? Or when the budget resets. *Fix:* classify the 90 % message (for example a rescue Escalation with "raise budget / wait for reset" options), and add one line on 100 %.
- **[low]** Adjective acceptance criteria (FR-13, FR-20). "The report contains no internal Factory detail the User does not need" and "avoids deep technical terms" cannot be tested. This is acceptable at hobby stakes, but FR-13 could be bounded cheaply. *Fix:* FR-13 could say "contains only: what was built, how to try it, what to check, open issues"; FR-20 is fine as a style rule.

## Scope honesty — adequate

§5 Non-Goals does real work. "Does not create the Blueprint", "does not merge into `main`", "No custom web UI" and "Not a 'dark factory'" each close off a reasonable assumption a reader could make. Deferrals are explicit: many Labs, Codex in v2, and FR-24 with a `[NOTE FOR PM]` at a real tension. The open-item count (3 inline `[ASSUMPTION]`s, 1 `[NOTE FOR PM]`, 5 open questions) suits hobby stakes. Problems:
- One FR is both in and out of scope.
- One accepted intent decision was dropped silently.
- One indexed assumption contradicts an open question.

### Findings
- **[medium]** FR-24 is both in and out of MVP (§6.1 vs §6.2). §6.1 includes "Daily Administrator report and Proposals (FR-23 – FR-26)", while §6.2 says "Agent interviews by the Administrator (FR-24) may follow". Epic extraction will read whichever it hits first. *Fix:* change §6.1 to "FR-23, FR-25, FR-26".
- **[low]** Holdout authorship (intent Q12) is missing. The User accepted "the user writes holdout scenarios as part of the Blueprint. The PO agent may draft some for the user to approve" (C17). The PRD implies the first half ("A check written in the Blueprint") but drops the PO-draft path, which is a real capability. *Fix:* add one bullet to FR-4 or the Glossary entry, or list it as a non-goal if it is intentionally dropped.
- **[low]** The Runtime assumption contradicts Open Question 1 (§10 "Runtime" vs §9 item 1). §10 indexes "state in repo files (technical item T2)" as an assumption, while §9 item 1 asks whether state lives "inside the product repo … or in a separate folder". It cannot be both assumed and open. *Fix:* keep it as an open question only, or mark §9 item 1 as "leaning: in repo (`.factory/`)".

## Downstream usability — adequate

The Glossary is strong: 33 terms, used with capitals throughout, and the §0 rule "no synonyms" is mostly kept. IDs are contiguous and unique: FR-1–FR-26, UJ-1–UJ-4, SM-1–SM-7 plus SM-C1–C3, NFR-1–NFR-5. Each feature section names the UJ it realizes, and each SM names the FRs it validates. The UJs have a named protagonist with context inline. The drift that remains is minor and is listed under Mechanical notes. Pulling sections out on their own mostly works. FR-11 is the exception: it depends on an external diagram ("the red arrow … in the 'Dark Factory' loop diagram"). The Glossary's Review Cycle definition already carries the meaning, so the diagram reference can move to the addendum.

## Shape fit — strong

The shape fits: a capability spec for a single-operator tool, with four light UJs that each carry a real moment (hand-over, answering, release test, Proposal review), and no persona apparatus. Operational SMs (cost per merged PR, first-pass approval) suit an internal tool. The chain-top role justifies the Glossary, ID discipline and traceability, and technical depth sits in the addendum as intended. The extra length is earned by the system's many parts, not by padding. No findings.

## Mechanical notes

- **Glossary drift.**
  - FR-8: "reports to its Leader" is left over from the superseded one-Leader-per-Epic model (intent Q6 says one Leader for the whole Factory); "the Leader" is correct.
  - §3 Channel example `dev1-to-tester` uses a non-Role ("tester") and implies multiple Dev Agents per Lab (superseded by Q7); use something like `lab1-dev-to-validator`.
  - FR-15: "An Escalation without this record is rejected by the receiving Agent". By the Glossary an Escalation goes to the User, so the term here should be "question".
  - §3 Inbox: "Feature reports" vs FR-13 "Release report". Pick one.
  - §3 Proposal: "change the Factory or the Blueprint, delivered as a PR" conflicts with FR-25, where Blueprint findings go to the PO or Architect Agent as Blueprint Change PRs. Narrow the definition to Factory changes.
  - "Lab loop" is used in §3 Review Cycle, FR-11 and FR-8, and "loop" in FR-6, but neither term is defined.
- **Cross-references.**
  - §4.4 "Realizes UJ-1, UJ-3": UJ-3 is Release testing, not review. UJ-2 (rescue Escalation via FR-11) is the better link.
  - FR-11 relies on an external diagram. Addendum §I has the frame path, so cite `cue_0015.jpg` there or drop the reference.
- **Assumptions Index roundtrip.** The three inline `[ASSUMPTION]` tags (FR-4, FR-8, FR-22) are all indexed. The "Runtime" index entry has no inline tag; it is implied by FR-2's "while the computer is on". Tag it inline or move it to §9.
- **Front matter.** Line 9 still reads "*Working title — confirm.*" Resolve it or drop it.
- **Required sections.** All are present for the stakes and product type. FR, UJ and SM IDs are contiguous with no duplicates.
