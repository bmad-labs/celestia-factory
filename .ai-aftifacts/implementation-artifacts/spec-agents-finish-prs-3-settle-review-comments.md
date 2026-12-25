---
title: 'Each review comment gets an answer and is resolved'
type: 'feature'
created: '2026-12-25'
status: 'done'
baseline_commit: '126f8a85'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A finding of the Review Lead stays open on GitHub after its repair, and nobody answers it. The User cannot see which comment is still a problem.

**Approach:** Section 3.3 of `sprint-change-proposal-2026-12-25-agents-finish-prs.md`, which the User approved: the owner of the PR answers, the Review Lead settles with `resolves`, and an open finding stops the `approve` and the merge (`CF415`).

## Boundaries & Constraints

**Always:** GitHub holds the state. Only the Review Lead settles a finding. A cut call is safe to repeat. The refusal names the open comment.

**Never:** Count a comment of the User as a finding. Resolve a comment that is no finding. Stop a merge that already started at the same SHA.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Answer, inline finding | `in_reply_to` names an inline comment | a reply in that thread | N/A |
| Answer, finding at PR level | `in_reply_to` names a PR comment | a PR comment that links the finding | N/A |
| Settle, inline | Review Lead, `resolves` | the reply, then the thread is resolved | N/A |
| Settle, PR level | Review Lead, `resolves` | the reply, then the comment is hidden as resolved | N/A |
| Repeated settle | same `request_id` after a cut call | no second reply; the finding is settled | N/A |
| Wrong Role | `resolves` from another Agent | nothing is written | `CF201` |
| No finding | `resolves` names another comment | nothing is written | `CF101` |
| Open finding | `approve` | no review is posted | `CF415` |
| Only an earlier finding is open | `send-back` with no new finding | the verdict is written | `CF101` when none is open |
| Open finding | grade, or merge of a Story, Plan, Retro, Proposal or design PR | no merge; the same request passes after the finding is settled | `CF415` |
| `celestia pr show` | open findings | each one with id, link, text and who wrote last | N/A |

</frozen-after-approval>

## Code Map

- `shared/domain/rules/review_findings.py` -- what a finding is, who wrote last, the text of `CF415`
- `shared/api/impl/github_gh_api.py` -- `review_threads`, `resolve_thread`, `hide_comment`
- `modules/github_writes/usecases/post_comment_usecase.py` -- the answer and `resolves`
- `modules/github_writes/usecases/show_pr_usecase.py` -- `open_findings`
- `modules/story/usecases/submit_verdict_usecase.py` -- `_check_settled`
- `modules/delivery/usecases/pr_merge.py` -- `refuse_open_finding`, called by each merge
- `skills/factory-{review-lead,delivery-manager,dev,po,architect,operations-director}/SKILL.md`

## Tasks & Acceptance

**Execution:**
- [x] Rule, adapter and command, with tests
- [x] `CF415` in the `approve` and in every merge
- [x] The record `review.thread` leaves the catalog: GitHub holds the state
- [x] Skills, PRD, spine, designs

**Acceptance Criteria:**
- Given the matrix, when each row runs, then a test shows the result.

## Implementation Notes

- GitHub has no thread for a comment at PR level, so an answer to it is a new PR comment with a link. "Who wrote last" reads that link.
- A PR that was open before this version can hold old findings. The Review Lead settles them once, before the next `approve` or merge.
- The App may do both GitHub calls: with the App's token on a scratch repo, `resolveReviewThread` and `minimizeComment` (`RESOLVED`) worked and were safe to repeat. The two reads worked on a public PR through `GitHubGhApi`.

## Spec Change Log

## Review Triage Log

| Id | Layer | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| B1, E1 | blind, edge | An old finding alone blocks both verdicts: `approve` is `CF415`, an empty `send-back` is `CF101` | real | patch | a `send-back` may be empty while an earlier finding is open; `test_should_send_back_with_no_new_finding_when_an_earlier_one_is_still_open` |
| B2, E5 | blind, edge | One `request_id` for two findings settles the second one with no reply | real | patch | the key of the reply holds the finding |
| B3, E4 | blind, edge | The Delivery Manager owns the Retro PR and has no instruction to answer | real | patch | skill, and `OWNERS` in the skill test |
| B4 | blind | An `approve` with a `suggestion` blocks its own merge until it is settled | by design | none | the Review Lead settles it right after the `approve`; `CF415` is no final answer |
| B5 | blind | The User can be asked to approve a PR with an open finding | real | patch | `grade` is refused `CF415` too, as FR-10 says |
| B6, V8 | blind, gap | Old texts about agreed threads; wrong retry rule in the Operations Director skill | real | patch | skills, `designs/README.md`, PRD |
| B8 | blind | No record that the App may settle comments | real | patch | Implementation Notes |
| B9 | blind | An answer to a PR comment that is no finding fails | real | patch | `pr_level_url` serves every PR comment |
| B10 | blind | A person can resolve a finding by hand | by design | patch | spine AD-16 says that it counts |
| B11, E8, V6 | blind, edge, gap | The marker rule reads quoted markers, or misses the marker of a text with a code fence | real | patch | `_FINDING_MARKER`; test over `comment_body` |
| B12 | blind | An account with the App's name but without `[bot]` counts as the App | real | patch | the login must be equal |
| B13 | blind | A broken GraphQL node raises a raw error | real | patch | `CF502` |
| B14 | blind | The answer of a mutation is not read | rejected | none | `gh api graphql` ends with an error when GitHub answers one |
| B16 | blind | The Retro merge checks findings late | real | patch | the check runs before the draft is marked ready |
| B17 | blind | The text of a PR finding shows the header | real | patch | `_HEADER` |
| B18 | blind | The Wiki publish PR is not named | real | patch | spine AD-16 |
| E2 | edge | The fix list misses an old open finding | real | patch | Delivery Manager skill |
| E3 | edge | A finding whose owner session ended waits for an answer that never comes | real | patch | Delivery Manager skill |
| E6 | edge | A finding that somebody opened again closes with the old reply | real | patch | the settle id has a counter |
| E7 | edge | A reply counts as a finding when the first comment of its thread was deleted | real | patch | `_is_finding` |
| E9 | edge | A cut between the item and a PR comment of an `approve` hides that finding for a moment | accepted | none | the retry posts it, and the verdict file makes the PR Silver |
| B19, E10, V1–V5 | all | Missing tests of the matrix | real | patch | tests for the queries, the order, the owner's answer, each PR kind and the cut `approve` |

## Verification

**Commands:**
- The four commands of `AGENTS.md` and the design checks: all pass (2026-12-25).

**UAT:** `TC-rc-01` PASS, run `tests/uat/run/2026-12-25-04/`.
