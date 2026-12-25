---
title: 'The User sets for each grade who approves the merge'
type: 'feature'
created: '2026-12-25'
status: 'done'
baseline_commit: '8e46f689a1bb510be7fdd31a25b4b47217bc2178'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The runner merges a Gold Story PR by itself and asks the User about each Silver one. The User cannot change this.

**Approach:** Section 3.4 of `sprint-change-proposal-2026-12-25-agents-finish-prs.md`, which the User approved: two keys in `factory.toml`, `gold_approver` (default `factory`) and `silver_approver` (default `user`).

## Boundaries & Constraints

**Always:** The runner reads the key at the grade and again at the merge. The Review Lead's `approve` and every check of the grade stay needed. A missing key keeps the behaviour from before.

**Never:** Merge a Bronze PR. Merge a Setup PR. Read a key for Bronze.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| No key | Gold / Silver | Gold merges; Silver asks the User | N/A |
| `gold_approver = "user"` | Gold grade | one question on the PR; merge only after a `silver-pr` record that approves this SHA | `CF401` |
| `silver_approver = "factory"` | Silver grade | no question, no assignment; the merge runs | N/A |
| Key changes to `factory` | the question is open, the User did not answer | the watch closes the question and tells the Delivery Manager once | N/A |
| Key changes to `user` | graded with no question | the merge is refused; a new `grade` request at the SHA asks the question | `CF401` |
| The User answered | key is `factory` | the watch leaves the question; a "no" stops the merge | `CF401` |
| Setup PR | any key | as before: the User is asked and merges | N/A |
| Wrong value, or a Bronze key | `factory.toml` | the config does not load | `CF608` |

</frozen-after-approval>

## Code Map

- `shared/domain/rules/pr_grade.py` -- `user_approves`
- `modules/delivery/usecases/execute_request_usecase.py` -- `_ask_approval`, `_ask_again`, `_merge_grade`, `_grade_outcome`
- `modules/observing/usecases/watch_github_usecase.py` -- `_end_needless_question`
- `shared/domain/rules/silver_review.py` -- the words of a question with no risk flag
- `shared/domain/rules/github_writes.py` -- `question_waits`: the default of an approval question ends no wait
- `shared/config/schemas/factory-config.schema.json`, `runtime/config/factory.toml`

## Tasks & Acceptance

**Execution:**
- [x] Keys, schema, defaults, with tests
- [x] Grade, repeated grade and merge read the approver
- [x] The watch ends a needless question
- [x] Delivery Manager skill, PRD, spine, designs, setup guide

**Acceptance Criteria:**
- Given the matrix, when each row runs, then a test shows the result.

## Implementation Notes

- The record kinds keep their names: a Gold question is a `silver-review` Escalation, and its answer is a `silver-pr` Decision Record.

## Spec Change Log

## Review Triage Log

| Id | Layer | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| B1, E1 | blind, edge | An approved merge repeats the old `CF401` for ever, because its request id is fixed | real | patch | `CF401` is in `RETRYABLE`; `test_should_merge_on_the_same_request_when_the_user_approved_after_the_refusal` |
| B2, E2 | blind, edge | The `:ask` grade id works once at one SHA | real | patch | the skill now uses `:ask:<n>` |
| B3, E4 | blind, edge | The watch does not see an answer that was recorded without `escalation_id` | real | patch | the watch reads the `silver-pr` decisions at the SHA |
| B4, E3 | blind, edge | With `factory`, the merge ignores a "no" of the User | real | patch | `refuses_silver` in `_merge_grade`; spine AD-16 says it |
| B5, E5 | blind, edge | The watch ends the question before it reads a new reply of the User | real | patch | `_user_wrote` keeps the question |
| B6, E11 | blind, edge | A late first question loses the package name and the licence | real | patch | `_recorded_flags`; a test with a new package |
| B7, E8 | blind, edge | A key that changes during a half-done merge strands the Story | real | patch | a run at `merging` for this SHA passes |
| B8, E6 | blind, edge | The merge notice ignores a moved head and a Story that does not wait | real | patch | two test rows |
| E7 | edge | A PR that was closed and opened again at one head gets no question | real | patch | `_ask_again` accepts the outcome `PR <n> closed` |
| E9, B16 | blind, edge | The grade outcome says nothing after a "no" | real | patch | "the User did not approve it" |
| E10 | edge | A question about an old head stays open when the Factory approves the new one | real | patch | `_close_superseded` after the grade |
| B9 | blind | The comment of an ended question stays as it was on GitHub | real, small | accept | `04-egress-api/github.md` says it; the User made the change |
| B10 | blind | Matrix rows without a test | real | patch | Bronze key, Setup PR, asked again, answered |
| B11 | blind | No UAT case | real | patch | `TC-ap-01` |
| B12 to B15, E12, E13 | blind, edge | `CF401` text, setup guide, README, skills and designs state the old rule | real | patch | all changed |
| B17 | blind | The Gold question does not say when to use reply 2 | real | patch | `NO_RISK_RECOMMENDATION` |
| B18 | blind | Two ways to find a Setup PR; approver values are plain strings | taste | reject | both rules exist from before; the schema holds the values |
| V1 | gap | No test sets a key on a Setup PR | real | patch | Silver with `factory`, Gold with `user` |
| V2, V3, V4 | gap | A repeated grade has too few tests | real | patch | five tests of the repeated grade |
| V5 | gap | No test of a review on a Gold PR that waits | real | patch | `test_should_send_the_review_to_the_dm_when_a_gold_pr_waits_for_the_user` |
| V6 | gap | The test of an answered question used a record that the Factory does not write | real | patch | same fix as B3 |
| B19 | blind | Long docstring lines | real | patch | reflowed |

## Verification

**Commands:**
- The four commands of `AGENTS.md` and the design checks: all pass (2026-12-25).

**UAT:** `TC-ap-01` PASS, run `tests/uat/run/2026-12-25-03/`.
