---
title: Sprint change proposal — no silent stop: Agents choose the next step, the runner guarantees one happens
date: 2026-12-06
trigger: research technical-reliable-agent-handoffs-2026-12-06 and the User's rule "the Factory never stops silently"
mode: batch
status: approved
approved_by: User, 2026-12-06, with decisions K replace RD-10 (DM decides, ledger ensures), L any write or message counts (RD-14), M 8 blocks per turn counted by the runner (RD-15)
---

# Sprint change proposal — no silent stop

## 1. Issue summary

Live runs show two failures that a production Factory cannot accept:

1. An Agent ends its turn without starting the next step, so the court stops with no message (R10, R21 on
   2026-12-06; J19, J20 on 2026-12-03).
2. An Agent asks the User in its pane, by `AskUserQuestion` or in plain text, and waits for an answer that
   never comes (J6, J8).

The research (`research/technical-reliable-agent-handoffs-2026-12-06/research.md`, 31 sources) finds that no
single control prevents this. A `Stop` hook can make an Agent go on working, but it fails open after 8 blocks,
on a timeout, on an API error, and in one known Claude Code stall [1][2][7]. Only a check outside the session
sees every case.

The User set two rules:

- **The Factory never stops silently.** Every Agent turn ends in a next step, or in a visible failure with an
  owner.
- **The sequence stays smart and dynamic.** The Agent decides what comes next. The runner does not route by
  fixed rules.

## 2. Impact analysis

- **Spine:**
  - New **AD-26 — Agents choose the next step; the runner guarantees one happens**.
  - AD-12 (wake): the sweep re-rings an owner.
  - AD-6: the fix-loop read stays.
  - RD-10 is replaced (decision K).
- **Design package:**
  - `05-claude-code-integration/hooks.md`: the `Stop` row covers every Role.
  - `04-egress-api/claude-cli.md`: every launch passes `--disallowedTools AskUserQuestion`.
  - New records `turn.ended` and `obligation.overdue`, through `_catalog.json` and `render_records.py`.
  - New command `celestia turn done`, through `_api.json` and `render_api.py`.
  - A new obligation table in `09-story-pipeline/obligations.md`.
  - `configuration.md` timings.
  - The `review-request` inbox kind is removed.
- **Epics:**
  - Story 9.15 is amended: its AC 1 and AC 4 move into the new Stories.
  - New Stories **9.19 Every turn ends with an outcome** and **9.20 Every obligation has an owner and a
    deadline**.
- **PRD:** no change. FR-17, FR-20, FR-27 and FR-34 already ask for these outcomes.
- **Code and Role skills:** today the `Stop` hook runs for Dev sessions only (`hooks.md:35`). The health digest
  checks only the shapes someone listed by hand (R12).

## 3. Recommended approach

Direct adjustment. Build 9.20 (the ledger) first, because it makes every miss visible from day one. Then 9.19
(the turn-end contract), then the amended 9.15. Effort: medium to high. Risk: medium. The ledger becomes a
second view beside the run states, so it is built as a projection of the records, never as its own store.

## 4. Change proposals

### 4.1 The rule: AD-26

**Agents choose the next step; the runner guarantees one happens.**

- **Dynamic routing.** An Agent decides what comes next from what it learned in its turn: whom to hand to,
  whether to send work back, park it, ask for help or escalate. The runner never picks the next Agent for a
  Story.
- **A turn ends with an outcome.** Between two `Stop` events of one session, the session records at least one
  outcome. An outcome is a recorded `celestia` write (a run move, request, Help Request, Escalation, decision,
  handover, PR, comment) or a `SendMessage` to another Agent. When the Agent judges that nothing comes next,
  it says so with `celestia turn done --reason "<why>"`. That writes `turn.ended` with `next: none`, so even
  "nothing to do" is visible.
- **The `Stop` contract, for every Role.**
  - The `Stop` hook asks the runner whether the turn has an outcome. If not, it blocks with a reason. The
    reason names the session's open obligations, the outcomes its Role may record, and `celestia turn done`.
  - It also blocks when `last_assistant_message` asks the User a question while no Escalation was opened in
    that turn. The reason then says: ask the owning Agent, or open an Escalation.
  - It allows the stop while `background_tasks` is not empty, because the session waits on its own work.
  - After 8 blocks in one turn, counted by the runner because Claude Code's own count restarts at every tool
    call, it allows the stop and the runner writes `turn.ended` `next: unsettled`. The ledger then takes over.
- **Obligations with deadlines.** Every record that asks for work opens an obligation, with an owner, a
  deadline and the record kinds that settle it. Two kinds:
  - An inbox item: its recipient acks it and records an outcome after the ack.
  - A live run state: its owner Role records the next move within the state's dwell limit.
  
  The ledger is a projection of the records, rebuilt on each runner loop.
- **Sweep.** For an overdue obligation, the runner rings the owner again, up to `rering_cap` times. Then it
  writes one `obligation.overdue` health problem for the Operations Director. After `escalate_after_min`, it
  opens one Escalation to the User. A late outcome settles the obligation and changes nothing more. The
  sweep is a reminder, never a decision.
- **The User channel is GitHub only.** Every Agent launch passes `--disallowedTools AskUserQuestion`, so the
  tool is not in the Agent's context. The `CF208` `PreToolUse` deny stays as a second net. A plain-text
  question to the User is caught by the `Stop` contract. An Escalation keeps its deadline and its default.

### 4.2 Amended Story 9.15 — Every handoff has an owner the runner checks

| AC | Old | New |
| --- | --- | --- |
| 1 | The runner sends the Review Lead one `review-request` item when every result at a feature or fix Story PR's head passes | **Removed.** The App Validator's pass reaches the DM as today. The DM decides the next step: review, send back, park or escalate. The open `validating` state is a DM obligation in 9.20, so a skipped decision is re-rung, then made visible. |
| 2 | The runner writes `building` for a fix-loop head and reads it | Unchanged: it is a state record, not a routing choice. |
| 3 | The runner assigns a passed setup PR to the User with one comment | Unchanged: it tells the User, and routes no Agent. |
| 4 | The health digest names three stall shapes | **Moved to 9.20**, as general obligation rows. |

### 4.3 New Story 9.19 — Every turn ends with an outcome

- **Given** any Role's turn that recorded no outcome and has no background task. **Then** the `Stop` hook
  blocks it once, with a reason that names the open obligations, the Role's outcome commands and
  `celestia turn done`.
- **Given** a turn whose `last_assistant_message` asks the User a question and that opened no Escalation.
  **Then** the `Stop` hook blocks it with "ask the owning Agent, or open an Escalation".
- **Given** a turn blocked 8 times, counted by the runner. **Then** the stop is allowed, and `turn.ended`
  `next: unsettled` is written.
- **Given** an Agent that judges nothing is next. **Then** `celestia turn done --reason` writes `turn.ended`
  with `next: none`, and the stop is allowed.
- **Given** any Agent launch. **Then** the command line holds `--disallowedTools AskUserQuestion`, and the
  `CF208` deny stays.

### 4.4 New Story 9.20 — Every obligation has an owner and a deadline

- **Given** an inbox item. **Then** it is an obligation of its recipient until the recipient acks it and
  records an outcome.
- **Given** a run state from the obligation table (owner Role and dwell limit per state). **Then** it is an
  obligation of that Role until the next move.
- **Given** an overdue obligation. **Then** the runner rings the owner again up to `rering_cap`, then writes
  one `obligation.overdue` problem for the Operations Director, then opens one Escalation after
  `escalate_after_min`. A late outcome settles it, with no duplicate ring.
- **Given** a runner restart. **Then** the ledger is rebuilt from the records, with the same deadlines.
- **Given** the R10 run evidence (a validation pass with no next step). **Then** the DM is rung again within
  `review_wait_min`, with no operator step.

### 4.5 Decisions for the User

| # | Question | Recommendation |
| --- | --- | --- |
| K | RD-10 had the runner send the Review Lead a review request. Keep it? | **Replace it.** The DM decides after a pass, and the ledger re-rings the DM if it does not. This keeps the routing dynamic, as you asked. |
| L | What counts as a turn outcome? | Any recorded Factory write or `SendMessage` by the session since its last `Stop`, or an explicit `celestia turn done --reason`. |
| M | How many `Stop` blocks per turn before the ledger takes over? | Chosen: 8, Claude Code's default, counted by the runner per turn. A gate the Agent cannot satisfy must not loop: one report counts about 570 re-prompts [8]. |

### 4.6 Artifacts that change on approval

- `ARCHITECTURE-SPINE.md`: AD-26 (new), AD-12 (sweep re-ring), and RD-10 replaced.
- `spec-factory-reliability`: CAP-19 and CAP-20, RD-10 replaced, RD-14 and RD-15 for L and M, Stories 19-20,
  the issue map and the memlog.
- `epics.md`: Story 9.15 amended; Stories 9.19 and 9.20 added; coverage map; `sprint-status.yaml`.
- Design:
  - `05-claude-code-integration/hooks.md` (Stop row);
  - `04-egress-api/claude-cli.md` (`--disallowedTools`);
  - `02-factory-records/_catalog.json` and the `P_*` schemas for `turn.ended` and `obligation.overdue`, then
    `render_records.py`, and remove `review-request`;
  - `03-ingress-api/_api.json` with `agent.turn.done`, then `render_api.py`;
  - `09-story-pipeline/obligations.md` (new);
  - `01-project-structure/configuration.md` (`rering_cap`, `escalate_after_min`, dwell limits);
  - RD-1 timings.
- `spec-9-15`: AC 1 and AC 4 rewritten, and TC-9.15-01 scenarios 1 and 4 moved.
- New `spec-9-19`, `spec-9-20`, `TC-9.19-01` and `TC-9.20-01`.

## 5. Implementation handoff

- **Scope:** moderate. One new spine rule, two new Stories, one amended Story.
- **First:** three short VM probes on the pinned Claude Code 2.1.308:
  - The `Stop` block and its reason, with the cap of 8.
  - `--disallowedTools AskUserQuestion` in a tmux session.
  - `claude agents --json` showing `waitingFor`.
  
  The docs describe 2.1.337. A different result changes 9.19 before its build.
- **Risk:** the Factory's doorbell already uses an `asyncRewake` `FileChanged` hook. On 2.1.308 an
  `asyncRewake` hook has no loop cap (that came in 2.1.333) [2]. The probe also checks that a doorbell that
  keeps exiting 2 cannot wake an Agent endlessly.
- **Success:** the next journey re-run ends with no operator workaround, no silent gap over the longest
  deadline, and every `turn.ended` with `unsettled: true` followed by a ring or an Escalation.

References [n] are the source table of the research report.
