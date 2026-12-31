# AI Software Factory — Non-Functional Requirements

Business intent: [intent.md](intent.md). Functional requirements: [fr.md](fr.md).

Sources:
- No repeated Definition of Done block exists; the sources are IDEA and CHAT, not stories.
- Each row cites the source (IDEA section, CHAT C#) or the question (Q# / T#). Tags: **S** IDEA text, **D** CHAT decision, **P** proposal.

## NFR-1 Product quality

| ID | Requirement | Target | Source |
| --- | --- | --- | --- |
| NFR-1.1 | The product matches the Blueprint. | 90% or more (Q26) | D C3 |
| NFR-1.2 | The product has high quality, "not like vibe coding". | Going down each feature (Q26) | D C3 |
| NFR-1.3 | Clear thinking is built into the product: agents state what they understood before they build, and record why they chose an approach. | — | S (Best practices) |
| NFR-1.4 | Reviews check that code is simple and easy to change, not only that tests pass. | — | P (V-SKILL, V-DARK) |

## NFR-2 Protect the user's focus

| ID | Requirement | Target | Source |
| --- | --- | --- | --- |
| NFR-2.1 | The factory asks the user only when documents and the team cannot answer. | — | S (Communication model) |
| NFR-2.2 | The user is notified only when a decision or a rescue is needed. Status updates never notify. | No daily limit (Q17) | D Q17 |
| NFR-2.3 | Rescue requests are fine but rare. | 10 or fewer interruptions a week (Q26) | D C3, P |

## NFR-3 Clear communication

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-3.1 | Every text to the user is clear in under 30 seconds. Technical terms are fine; code is quoted inline, never referenced by file and line alone (C20). | S (Communication model) |
| NFR-3.2 | Agents say clearly what they care about and what they understood; the user's stated priorities are written where all agents read them. | S (Best practices), P (V-SKILL) |
| NFR-3.3 | Agents use the Blueprint's terms the same way everywhere. | P (V-SKILL) |

## NFR-4 Access control and safety

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-4.1 | No agent merges into main. | D C8 |
| NFR-4.2 | No agent changes the Blueprint directly; changes go by PR, and the PR grade says if the user merges it (FR-4.5). | D C10, D Q24 |
| NFR-4.3 | No agent changes the budget, the factory settings, the agent permissions or the workflows without the user's merge. Every other factory change needs a second agent's approval. | D Q24 |
| NFR-4.4 | The dev agent cannot read holdout scenarios. Only the app validator runs them; the review lead sees the results. | D C11, D Q28, P (T6) |
| NFR-4.5 | Only the delivery manager, the review lead and the operations director may ask the user. The PO and Architect agents reach the user only through Blueprint PRs. | S (Communication model), D Q15 |

## NFR-5 Reliability

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-5.1 | After a stop or crash, the factory resumes with no story lost or done twice. | P (FR-1.2, T1) |
| NFR-5.2 | A story waiting for the user does not stop other stories. | D Q11 |
| NFR-5.3 | The factory stays inside a money or token budget the user sets. | D Q27 |

## NFR-6 Auditability

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-6.1 | Every agent conversation is written to a channel file, a PR or a GitHub issue. | S (Communication model) |
| NFR-6.2 | Every agent keeps a diary of journal and decisions. | S (Agent design) |
| NFR-6.3 | Each lab and the factory keep a wiki of what was done, why, and which decisions were made. | S (Lab design, Factory design) |
| NFR-6.4 | Any decision can be traced from a story to where it was made and to the Blueprint part behind it. | P |

## NFR-7 Continuous improvement

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-7.1 | The factory gets better over time, from its own history. | S (Imagination), D C3 |
| NFR-7.2 | The operations director reviews the factory every day. | D C9 |
| NFR-7.3 | Each merged proposal is checked later against the measure it should improve. | P (V-HARNESS) |

## NFR-8 Success measures

| ID | Measure | Proposed target | Source |
| --- | --- | --- | --- |
| NFR-8.1 | User interruptions per week | 10 or fewer | D C13, D Q26 |
| NFR-8.2 | Share of PRs merged to staging without user help | 80% or more | D C13, D Q26 |
| NFR-8.3 | Holdout scenario pass rate | open | D C13 |
| NFR-8.4 | Accuracy: share of acceptance criteria and holdout scenarios that pass in the release test | 90% or more | D C13, D Q26 |
| NFR-8.5 | Quality: problems the user finds per release, plus defects found within 14 days after merge | Going down each feature | D C13, D Q26 |
| NFR-8.6 | Do not chase: PR count or speed alone | — | P (RESEARCH) |

## NFR-9 Portability (Milestones 2, 3, 4)

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-9.1 | The factory behaves the same on macOS and on Linux: same commands, same records, same rules. | S (CHAT-2 item 3), P (Q32, Q33) |
| NFR-9.2 | The factory behaves the same in Claude Code and in OpenCode: same rules and guards, same records. | S (CHAT-2 item 2), P |
| NFR-9.3 | Choosing BMAD v6 or v7 changes only the BMAD skills and the ticket layout, not the factory rules. | S (CHAT-2 item 1), P (Q29) |

## NFR-10 Isolation (Milestones 5, 6, 7)

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-10.1 | In the sandbox, the agents cannot read or change files outside the product and the factory's own folders. | S (CHAT-2 item 5), D (PRD NFR-2, 2026-10-30) |
| NFR-10.2 | In the sandbox, secrets stay out of the agents' reach: the GitHub App key, the model login and the chat channel tokens. | P (T16) |
| NFR-10.3 | The web UI and the chat channels never show a secret, a login code or a token. | P (PRD NFR-2) |

## NFR-11 Fixed rules under dynamic config (Milestone 8)

| ID | Requirement | Source |
| --- | --- | --- |
| NFR-11.1 | No workflow or gate config can turn off NFR-4.1, NFR-4.2, NFR-4.3, NFR-4.4 or NFR-5.3. | P (Q43) |
| NFR-11.2 | Every change of the factory settings is a PR the user merges, and every merged change can be undone. | D Q24, P (Q44) |

## Open items

- Business targets are set (Q26). The daily budget amount is a setting the user fills in (Q27). The maximum number of labs is a setting, default 5 (C36).
- Milestone 1 technical items are answered ([confirm-tech.md](confirm-tech.md)).
- Milestones 2–8: business items Q29–Q47 ([confirm-po.md](confirm-po.md#4-after-mvp-milestone-questions)), technical items T13–T21 ([confirm-tech.md](confirm-tech.md#after-mvp-milestone-items)).
