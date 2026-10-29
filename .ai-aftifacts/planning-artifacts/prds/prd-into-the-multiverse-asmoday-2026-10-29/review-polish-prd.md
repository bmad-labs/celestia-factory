# Polish Review Log: prd.md

Date: 2026-10-29
Review: `bmad-review` with lenses `structure`, then `prose`. Reader: humans. Style: Microsoft Writing Style Guide, plain short sentences.
Read of the document: it helps TanNT and the later BMAD-METHOD workflows (architecture, technical design, epics) understand what the Factory must do.
Structure model: Strategic/Context (Pyramid). The shape fits. No sections were cut, merged or renumbered.

Hard limits held: meaning, scope, numbers and targets unchanged. FR, SM, NFR and UJ IDs and section numbers unchanged (FR-27 to FR-31 stay out of order). Frontmatter unchanged. All 7 inline `[ASSUMPTION]` tags kept word for word.

## Edits applied (22)

| # | Where | Change | Why |
|---|-------|--------|-----|
| 1 | §0 | "BMAD workflows" → "BMAD-METHOD workflows" | Same name as everywhere else |
| 2 | §1 Vision | "Inside, agents work" → "Inside, Agents work" | Means the Factory's Agents (glossary term). First paragraph keeps lowercase "agent" because it describes the User's sessions today |
| 3 | UJ-1 | "with BMAD" → "with BMAD-METHOD" | Same name |
| 4 | UJ-3 title | "on staging" → "on the Staging Branch" | Glossary term |
| 5 | §3 Glossary | Moved Initiative above Feature/Epic/Story | Groups the project-structure terms. Defines the container before its contents |
| 6 | §3 Glossary | Moved PO Agent and Architect Agent below Release, next to the other Role entries | Their definitions use Epic, Story and Ticket Tree; those terms now come first. Roles sit together |
| 7 | §3 Initiative | "Tickets" → "tickets" | "Ticket" is not a glossary term. The Story entry uses lowercase "ticket" |
| 8 | §3 Inbox | "Feature reports" → "Release reports" | FR-13 calls it "Release report"; §6.1 too. One name only |
| 9 | §4.0 | "builds one ticket", "next ready ticket", "marks tickets done" → Story / Stories | Glossary term. The Story entry already says a Story is one BMAD-METHOD ticket |
| 10 | FR-30 | "one ticket per run" → "one Story per run" | Same as 9; the FR title already says "per Story" |
| 11 | FR-30 | "`blocked` with an intent gap goes…" → "A Story `blocked` by an intent gap goes…" | The sentence had no subject |
| 12 | FR-31 | "honours" → "honors" | US spelling, like the rest of the PRD ("analyzes") |
| 13 | FR-3 | "effort and compaction threshold" → "effort level and context compaction threshold"; "which profile ran" → "which Agent Profile ran" | Matches the Agent Profile glossary entry |
| 14 | §4.3 Description | Added comma: "When the Lab is done, it opens a PR." | Typo |
| 15 | FR-11 | Removed the repeated Review Cycle definition. Kept the diagram pointer: "A Review Cycle (§3) is the red arrow from Code review to Pick…" | Same sentence was already in §3 |
| 16 | FR-15 | "An Escalation without this record is rejected by the receiving Agent." → "The receiving Agent rejects any question without this record." | Active voice. §3 defines Escalation as a question to the User, and the User is not an Agent. The FR is about any question that goes up a level, which includes Escalations |
| 17 | FR-16 | "Lab Agents report and ask only to the Leader." → "The Dev Agent and the App Validator report only to the Leader and ask only the Leader." | "Lab Agents" is not a glossary term. Also fixes "ask … to" |
| 18 | §5 | "the User and BMAD" → "the User and BMAD-METHOD" | Same name |
| 19 | §6.1 | "PO split" → "PO Agent split" | Glossary term |
| 20 | SM-1 | "Feature reports, split approval" → "Release reports, split approvals" | Same as 8; plural to match SM-9 |
| 21 | SM-9 / NFR-2 | SM-9: "Feature reports" → "Release reports". NFR-2: "This is enforced by tool permissions and hooks, not only by instructions." → "Tool permissions and hooks enforce this, not only instructions." | Same as 8; active voice |
| 22 | §10 closing paragraph | Split the long paragraph into four labeled bullets under "These items are decided, not assumed:". Also "PO and Architect Agents" → "PO Agent and Architect Agent" and "staging-to-main" → "Staging Branch to `main`" | It was one long run-on paragraph in a section titled "Assumptions"; the label keeps decided items apart from assumptions. Glossary terms. Same items, same wording otherwise |

## Findings not applied (owner to decide)

1. **§4.4 "Realizes UJ-1, UJ-3".** Supervisor review links only loosely to UJ-3 (staging test). UJ-2 (rescue Escalation after three Review Cycles, FR-11) may fit better. Changing traceability changes meaning, so this is left as is.
2. **§4.7 has no "Realizes UJ-…" line.** Every other §4 subsection has one. No UJ covers memory. Either add a UJ or accept the gap.
3. **§10 "Runtime" assumption has no inline `[ASSUMPTION]` tag.** §0 says every guess is tagged inline and listed in §10. Runtime (T2) also conflicts with §9 Q1, which asks the same T2 question as open. Decide: tag it inline (e.g. under FR-2 or NFR-4), or drop it from §10 while Q1 is open.
4. **NFR-6 quote "Clear thinking and embedded the clear thinking into the product".** The grammar is broken, but it is quoted as the User's rule. §1 paraphrases it correctly. Not changed, because it is a quote.
5. **Leader creates Stories (FR-27 "opens Stories", FR-30 "turns it into Stories")** while the PO Agent owns the Ticket Tree (§3, FR-29). This may be intended (Leader asks, PO Agent writes) but is not stated. It is a content question, so not changed.
6. **NFR-2 cites only FR-25 and FR-26** for Protected Files. Those FRs cover Factory rules, Agent Profiles, skills and the Blueprint. No FR covers Holdout Scenarios, User Priorities, CI workflows or permission settings. The citation is not wrong, only partial. Not changed.

## Preserved on purpose (looks cuttable, serves the reader)

- The same notification rule appears in §1, §2.1, UJ-2 and FR-17. Each one does a different job (vision, job, journey, requirement). Kept as reinforcement.
- The App Validator duties appear in §3, the §4.3 Description and FR-8. Kept, because the FR is the testable statement.
- FR-22's `[ASSUMPTION — T5]` repeats the Curator glossary entry. Kept, because tag text must not change.
- §4.0 stays before §4.1, and FR-27/FR-28/FR-29–31 stay out of numeric order, because the IDs are stable.
