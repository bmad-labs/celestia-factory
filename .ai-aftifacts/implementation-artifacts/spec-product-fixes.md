---
title: 'Take over the Factory fixes that one product made'
type: 'bugfix'
created: '2026-12-25'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '73d5d440'
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** One product fixed its installed Factory 9 times, and the release does not hold these fixes. Each install stops with `CF615`, and someone puts the fixes back by hand. A new `factory.toml` key in the same push as a new release also blocks the deploy (`CF608`), and the setup guide does not say so.

**Approach:** Take over the 9 fixes, repair what the review finds in them, add tests and the design text, and add the note to the setup guide.

## Boundaries & Constraints

**Always:** The purpose of each product fix stays. A Decision Record with no `approves` still approves. No name of a company or a product enters this repo.

**Never:** No change to the product's own settings, for example its budget. No new feature.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Recorded "no" | newest record at the PR and SHA has `approves: false` | no approval | merge refused `CF401` |
| Setup PR sent back | validated head, a repair move after the last `validating` move | one comment, PR becomes a draft at any head | a failed draft is tried in the next loop |
| User's own draft | draft, and the newest setup comment is not a sent-back one | nothing changes | N/A |
| Merge by hand | run `merged`, spec not `done` | sync writes one status-only `done` | unreadable plan or run: log only |
| Lab Agent with no session | inbox item waits | no obligation row | N/A |
| Owner caught up | open owner question, no overdue row, no restart limit | question closes with one comment | records, plan or health file that does not read: closes nothing |
| Standing problem, acked | no digest due | no new item | N/A |
| `/compact` | checkpoint exists, session idle | typed at once | gate refuses: typed on an idle tick 3 min later |
| Budget changed in the day | higher / lower value | counts now / counts the next day | unreadable config: the day's value stays |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/decision.py` -- `approves_plan`, `approves_silver`, `copy_text`
- `runtime/celestia/modules/delivery/usecases/announce_setup_ready_usecase.py` -- hold and lift of the draft
- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` -- `_write_merged_done`
- `runtime/celestia/shared/domain/rules/obligations.py`, `modules/clocks/usecases/sweep_obligations_usecase.py` -- rows and the close of a settled question
- `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py`, `modules/metering/usecases/sum_meters_usecase.py`, `modules/sessions/usecases/compact_session_usecase.py`, `shared/files/repositories/wiki_file_repository.py`
- `skills/factory-{delivery-manager,po,validator}/SKILL.md`, `docs/setup-guide.md`
- Design text: `sprint-change-proposal-2026-12-25-product-fixes.md` section 2

## Tasks & Acceptance

**Execution:**
- [x] The files of the Code Map -- take over the product's code -- the release holds the fixes
- [x] The test beside each file -- one test or more for each matrix row
- [x] `docs/setup-guide.md` -- release first, new setting second

**Acceptance Criteria:**
- Given a product that holds these 9 fixes, when it installs the next release with `--force`, then nobody puts one of these fixes back by hand.

## Implementation Notes

- `approves` is required by the command for `split`, `new-epic` and `silver-pr`; the record schema keeps it optional, so older records still read.

## Spec Change Log

## Review Triage Log

Three reviewers read the diff: blind, edge cases, verification gaps. Findings with one cause stand in one row.

| Finding | Verdict | Route and evidence |
| --- | --- | --- |
| The question about a late owner hides its own parked row, closes, and opens again | high | patch: `_open_escalation` skips it |
| A plan, health or listing fault closes a standing question; an empty log blocks every close | medium | patch: explicit "every source read" facts |
| Setup PR: sent back then parked, moved head, same SHA twice, the User's draft | medium | patch: the last repair or `validating` move, and the newest setup comment, decide |
| One unreadable run log stops the staging sync | medium | patch: that Story is skipped |
| A restart types a second `/compact` | medium | patch: typed again only after 3 min |
| A health problem of an earlier session returns at once | medium | patch: a health record counts from the session start |
| PO and Delivery Manager skills: "wait" answers, second id at one head; Validator: the merge is not fetched yet | medium | patch |
| Tests missing: `approves` required, budget fallback, unsettled turn, real close, User's draft | medium | patch: one test each |
| 10 calls in UAT cases lack `approves`; `shared-domain.md` and R83 are old | medium | patch |
| "The Agent is no longer late" is untrue for an ended session | low | patch: the comment names both reasons |
| `/compact` typed late uses the older checkpoint; a line the gate always refuses is not reported | medium | defer |
| A new Lab session gets no ring when the earlier one used them up | medium | defer |
| A recorded "no" settles the plan row | false | the `plan/` push before the question settles it first |
| `done` is written over a status set back by hand | false | run state `merged` is the fact; a new claim moves it |
| A problem that heals and returns waits for the next digest, at most 15 min | low | stated in the docstring |
| A problem whose Delivery Manager item was refused waits for the next digest, at most 15 min | low | reject: the next digest carries it |
| The User's reply arrives in the minute the question closes | low | reject: the reply still reaches the Delivery Manager |

## Verification

**Commands:**
- The four commands of `AGENTS.md` section 9 and the design checks -- expected: no failure

**UAT:** TC-2.5-03 PASS on the VM, `tests/uat/run/2026-12-25-01`. The other rows have no VM case: their tests run the staging sync on real Git repositories and the question close through the real runner wiring, with a stand-in GitHub. The draft and the comment on a real Setup PR are not observed.

**Smell check:** accepted Long Parameter List at `sweep_obligations_usecase.py` `__init__`, which grew by one injected use case like its neighbors.
