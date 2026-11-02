# Sprint Change Proposal — 2026-11-02

Project: celestia-factory. Author: build leader. Approver: TanNT (User).

## 1. Issue Summary

Three problems drive this change.

1. **The deferred register mixes four different kinds of entry.** It holds 40 entries. Two are already
   fixed but still listed as work. About fifteen are accepted MVP risks that no Story will ever close.
   About nine wait on a later Story, and each names that Story. About nine need a design decision that no
   document has made yet.
2. **A progress review found four bookkeeping defects.** `epic-1` reads `in-progress` while all 18 of its
   Stories and its retrospective are `done`. Two register entries are stale. The `AGENTS.md` section 15
   rsync command fails with `Too many authentication failures`, so every verifier had to correct it by
   hand. Retro action `RETRO-2-07` is open.
3. **Story 3.4 closed with two approved design clauses that have no code.** The Protected Files hook still
   keys by Role, so a setup Story cannot write its own config. The `main` → `staging` sync does not write
   a merged setup Story's `done`. Both are registered with a blocker.

Evidence: `.ai-aftifacts/implementation-artifacts/deferred-work.md` (40 entries),
`.ai-aftifacts/implementation-artifacts/sprint-status.yaml:38`,
`tests/uat/run/2026-11-02-06/summary.md`, commit `ced2d3f`.

## 2. Impact Analysis

**Epic impact.** No Epic changes scope or order. Epic 1 needs a status correction only. Epic 3 gains one
Story (3.8) for the code items that need no later Epic. Epics 4 to 7 keep their Stories.

**Story impact.** No existing Story is re-sliced. Story 4.2 gains an explicit duty (it already owns
`can_claim`, so it must also close `CF410` and the budget guard). Story 5.7 gains the setup `done` write.
Story 5.9 gains the DM wake on a readiness drop. Those duties are already implied by the register.

**Artifact conflicts.**

| Artifact | Conflict |
| --- | --- |
| PRD FR-36 vs `modules.md` | The PRD lists pause among the four ends that need a final save; the design gives pause a plain notice and `shutdown_notice.py` leaves pause out |
| AD-13 vs `status-line.md` | Both say readings older than 5 minutes are ignored "for the guards"; the spend guard must still count them |
| `P_ALERT` schema vs Story 1.17 | The schema closes `rule` to four values and requires `agent_id` and `session_id`; a runner deploy alert has neither |
| `06-data-modeling/budget.jsonc` vs the meter | The doc calls the runner the writer of every pass; a faithful write per 5 s tick adds about 17,000 snapshot versions a day |
| AD-1 vs `registry/stop.json` | The spine names only the factory stop; the file now holds two sequences |
| `agent.records.show` contract | No page or size bound, so a `.md` page can exceed the 25,000-token rule |
| `_api.json` `control.hold` | Requires `common:agentId`; the User command and skill take a display name |
| `designs/` vs Story 3.1 | The Blueprint section hash rule, the `anchor` meaning and the setext rule live only in the Story 3.1 spec |
| `designs/` vs BMAD | The project-flow file formats exist only in the installed BMAD skills |

**Technical impact.** Two code areas change: the Protected Files hook (write rights) and the message
recorder (socket addressing). Both sit on paths every Role uses, so both need a mutation test.

## 3. Recommended Approach

**Option 1, direct adjustment.** No rollback, no MVP change. The MVP scope holds: every item below is
either bookkeeping, a design clause, or a small self-contained fix.

Rationale: the 3.4 work is correct as shipped. The gaps are unnamed rules and stale records, not wrong
code. A rollback would lose a verified Story and would not close the design gaps.

Effort: Group 0 about 30 minutes. Group 1 one design session. Group 2 one Story (3.8), about three build
sessions with UAT. Risk: medium for Group 2, because the hook and the message recorder are shared paths.

## 4. Detailed Change Proposals

### Group 0 — Bookkeeping, no Story, no design change

| # | Change | Where |
| --- | --- | --- |
| B1 | `epic-1: in-progress` → `done` | `sprint-status.yaml:38` |
| B2 | Remove the two stale entries (pytest/ruff pin, `jsonschema` pin): `AGENTS.md:24,26,256-258` now pin all three | `deferred-work.md:7-11` |
| B3 | Fix the rsync command: add `-e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts"` | `AGENTS.md` section 15 |
| B4 | Keep the "unserved command answers `CF999`" entry: 7 of 32 agent methods still have no handler (`agent.request`, `agent.board.status`, `agent.run.set`, `agent.review.verdict`, `agent.holdout.result`, `agent.worktree.list`, `agent.session-log`) | register, unchanged |

### Group 1 — Design-only corrections (one approved batch, no code)

| # | Decision | Smallest correction |
| --- | --- | --- |
| D1 | Blueprint section hash rule | Move the implemented rule (GitHub slug anchor, heading line included, next same-or-higher heading, whitespace collapsed, LF, fenced blocks skipped) from the Story 3.1 spec into `designs/README.md` or `01-project-structure/shared-domain.md` |
| D2 | `blueprint_refs[].doc` may point anywhere | Add a pattern limited to `.ai-aftifacts/planning-artifacts/{intent,prds,architecture,design,holdouts}/**` to `factory-plan.schema.json` |
| D3 | Heading forms | State that ATX headings only count as Blueprint sections; a setext title is not a section |
| D4 | BMAD project-flow formats | Cite the installed paths (`epics.md`, `sprint-status.yaml`, `epic-<N>-context.md`) in `06-data-modeling/README.md` and say the Factory reads them, BMAD writes them |
| D5 | Five-minute meter rule | AD-13 and `status-line.md`: "ignored for the plan windows"; the spend guard counts every reading of today |
| D6 | `budget.json` freshness | State the write rule: a pass writes only on change; `updated_at` is not a freshness stamp; `archive/budget/` keeps one version per change |
| D7 | Rate-limit pause with no `resets_at` | State the end rule that the code already implements: a fresh reading with both windows below 90 %, or the User resumes |
| D8 | `FileChanged` bell turn shape | `wake.md`: the bell arrives as a task notification, not a user turn; an Agent that reads only user turns must read the notification |
| D9 | `control.hold` input | `_api.json`: accept a display name, as `user-control.md` and the `factory` skill promise |
| D10 | `records show --path` bound | Add a size cap or a page field, so a Wiki page cannot exceed the 25,000-token rule |
| D11 | Pause and the final save | Decide: a pause stops no process, so it asks for no final save. Record it in the PRD corrections table, not the PRD |
| D12 | Runner deploy alert | Add a `runtime-mismatch` rule to `P_ALERT`, with `agent_id` and `session_id` optional for that rule only |
| D13 | `registry/stop.json` | Name the file and its two modes (`factory` stop, per-session restart) in AD-1 and `06-data-modeling/`; decide whether `control.status` reads `restarting` |
| D14 | Reparented process binding | Record as an accepted MVP risk in the spine MVP scope: a detached grandchild binds as the User and may call `control.*`; the post-MVP sandbox closes it |

### Group 2 — Code now, one new Story: Story 3.8 "Clear the deferred items Epic 3 can prove"

| # | Item | Proof it can close now |
| --- | --- | --- |
| C1 | AD-9 branch-keyed Protected Files hook: `story/*` → Story row, `setup/*` → Setup row | The clause is approved (`ced2d3f`); `protected_path.py` reads the Role alone |
| C2 | Map a `SendMessage` socket address (`uds:…/<pid>.sock`) to its registry session, so the message is recorded | Measured 2026-11-03; the pid is in the path and the registry has it |
| C3 | `celestia status` shows `control.json` `pause_reason` | `06-data-modeling/control.jsonc` calls it "plain words for status" |
| C4 | A corrupt or missing shipped `factory-plan.schema.json` answers `CF610` and names the file | `YamlPlanRepository` fails at construction today |
| C5 | Retro `RETRO-2-07`: an unserved `agent.*` command answers a named Factory code, not `CF999` | 7 methods are still unregistered; each future Story closes one |
| C6 | `records show --path` cap (code half of D10) | Same Story as the design line |
| C7 | Investigation: `claude agents --json` listed only the User's session | One live check with the Factory `CLAUDE_CONFIG_DIR`; VM |
| C8 | Investigation: `celestia stop` took over 3 minutes and was killed | Reproduce on the VM; the same run had a `git fetch` timeout |

C7 and C8 may end in a deferred entry with evidence instead of a fix. They are investigations, not fixes.

### Group 3 — Blocked, keep with the named owner

| Item | Owner |
| --- | --- |
| Lab session recovery (1.11) | Epic 4 (4.3, 4.9) |
| `CF410` pause gate has no reader (1.14) | Story 4.2 |
| Claim guard `CF408`/`CF409` has no caller (1.15) | Story 4.2 |
| Notice senders for Epic restart, Story end, daily run (2.7) | Stories 3.x, 4.x, 7.3 |
| Gold readiness checks answer no (3.4) | Story 5.9 |
| No DM wake on a readiness drop (3.4) | Story 5.9 |
| Sync does not write a setup Story's `done` (3.4) | Story 5.7 |
| Wake step 4 not built (1.12, 1.14) | Deferred by AD-12; no MVP owner |
| `SessionStart` report lost under the 2 s timeout (1.12) | Design decision; needs a spooling rule |
| No record when a wake reaches no rung (1.12) | Needs a `wake.*` record kind |

### Group 4 — Accepted, close with a note in the register

Crash retry budget in memory (1.11); `last_client_activity` counts control clients (1.12); status summary
groups Agents as counts (1.16); records paging has no cursor (2.3); `StopFailure.error` is `unknown`
(1.18); `budget.json` `guard` cannot name the limit (1.15).

## 5. Implementation Handoff

**Scope: moderate.** One new Story (3.8) plus a design batch plus bookkeeping.

| Recipient | Responsibility |
| --- | --- |
| Build leader | Group 0 now; write the Group 1 proposal and apply it after approval; dispatch Story 3.8 |
| Builder subagent | Story 3.8 code (C1 to C6) and the two investigations (C7, C8) |
| Verifier subagent | Gates, mutation tests on the hook and the recorder, UAT on `factory-lab` |
| Reviewer subagent | Independent review of Story 3.8 |

**Sequencing.** Group 0 first (it changes the register the rest reads). Then Group 1, because C4, C5 and
C6 depend on the codes and bounds it names. Then Story 3.8. Group 3 waits.

**Success criteria.**
- `epic-1` reads `done`; the register has no entry that a later Story did not name.
- Every design conflict in section 2 has one clause, and the design checkers pass.
- Story 3.8: a setup Story can write `.factory-runtime/config/**` through the hook; a socket-addressed
  message is recorded; `status` shows the pause reason; a corrupt plan schema answers `CF610`; an
  unserved command answers a named code; gates and UAT pass on the VM.
- `AGENTS.md` section 15 rsync runs without a manual correction.

**Post-approval bookkeeping (checklist 6.4).** Add `3-8-clear-the-deferred-items-epic-3-can-prove:
backlog` to `sprint-status.yaml` and to `epics.md` under Epic 3.

## Approval

Approved by TanNT on 2026-11-02: all groups. Group 0 is applied; the Story 3.8 entry is in `epics.md`
and `sprint-status.yaml`. Group 1 follows as its own approved design batch. Group 3 waits for its owner
Stories.

During the build, the C6 acceptance criterion was worded "refuses with the bound named", while the
approved design clause in `c516f8a` has `records show` answer the head of the file and name the cut. The
criterion in `epics.md` now matches the design; the design clause is the approval behind it.
