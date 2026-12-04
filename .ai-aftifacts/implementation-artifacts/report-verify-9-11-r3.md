# Verify report round 3 — Story 9.11: The User's words reach the Agent

Object: `feat/9-11-user-words`, head `7d641b1`, base `6d9e69c`; clause 16 at `f787e78`, round-2 fix at
`7d641b1`. Verdict: **PASS**, one low documentation finding. No product defect found.

Gates ran on a pristine `git archive 7d641b1` export at `/tmp/verify-9-11-r3`; mutations ran in a copy
at `/tmp/verify-9-11-r3-mut`. No product file, design file, record or test was edited; no VM, merge or
push was started.

## Gates (on `7d641b1`)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted — PASS |
| 2 | `ruff check` | All checks passed — PASS |
| 3 | `pytest` | **6140 passed, 0 failed** — PASS (matches the record) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail — PASS |

Design checks: `tools/check_api.py` 47 methods / 280 negative cases / 0 problems;
`tools/render_agent_commands.py --check` clean. PASS.

## Triage P1–P3, M1–M6

| Id | Verdict | Evidence |
| --- | --- | --- |
| P1 inline fault loses words | PASS | `_inline_comments` answers `None` on a fault (`watch_github_usecase.py:422-438`); `_report_review` returns False and writes nothing (`:392-405`); a skipped review holds the cursor at its own time (`:211-217`). Fault-then-retry test green; returning `()` fails it |
| P2 ready after the approve push | PASS | Plan ready runs before `_approve` (`execute_request_usecase.py:735-737`), Retro at `:791`, Story at `:1447` before the check run. Removing the early Plan call fails the ready-fails-then-retry test (`CF402`, not `CF501`) |
| P3 hollow edit-guard tests | PASS | cursor and fixture both at `NOW` in the reply, Plan and Silver edit tests; deleting each guard fails its own test (3/3) |
| M1 node-id key change | PASS | `pull_reviews` reads `node_id` and keeps `numeric_id` (`github_gh_api.py:288-293`); `PullReview.id` is the node id, `numeric_id` for inline reads (`github_objects.py:158-175`). Reverting to the numeric id fails the API test |
| M2 later inline comment | PASS | every non-fresh review's inline comments are read each loop and keyed by comment id (`watch_github_usecase.py:205-216`, `github_watch.py:245-257`). Disabling that loop fails the later-comment test |
| M3 20,000 total cap | PASS | `CONTEXT_CHARS = 20_000` and the whole-context cut (`silver_review.py:27,99-114`); 13-flag test measures 21,298 without the cap and fails |
| M4 Plan-only ready | PASS | `_ensure_ready(state, kind)` readies Plan only and refuses any other kind with `CF101` naming it (`execute_request_usecase.py:1986-1999`); `from_params` refuses `draft` on a non-plan PR (`open_pull_request_request.py:50-55`). Story-draft merge test and Story-draft open test each fail when its check is removed |
| M5 untested branches and text | PASS | fault test (P1), PO skill pin (`test_po_skill_plan_approval.py:97-115`), line-bound test (300 KB line), total-quote-bound test (12 long lines). Removing the total-quote cut or the skill's `draft: true` fails its test |
| M6 `CF208` names a DM route | PASS | clause 16 sentence (`error_codes.py:75-76`, design `error-codes.md:25`); the error-code sync test fails on the old sentence |

L1 is recorded with owners: assignee login shape → `9.11 follow-up`; review/comment id collision and
`_body(None)` / wiki ready → accepted. The Story record's deferred list carries those rows.

## Mutations (each applied in the copy, each reverted)

| Fix removed | Test that failed |
| --- | --- |
| P1: `_inline_comments` returns `()` on a fault | `test_should_skip_the_review_when_the_inline_read_fails_and_retry_it_next_loop` — wordless item written, retry sees it |
| P2: early Plan `_ensure_ready` deleted | `test_should_leave_the_head_at_the_record_when_ready_fails_so_a_retry_merges` — `CF402` instead of `CF501` |
| P3a: reply guard deleted | `test_should_keep_one_item_and_advance_the_cursor_when_the_user_edits_the_comment` |
| P3b: Plan guard deleted | `test_should_keep_one_plan_item_and_advance_the_cursor_when_the_user_edits_the_comment` |
| P3c: Silver guard deleted | `test_should_keep_one_review_item_and_advance_the_cursor_when_the_user_edits_the_review` |
| M1: review id back to numeric | `test_should_read_the_reviews_of_a_pull_request_when_the_watch_waits_for_the_user` — `('1000',…) != ('PRR_kwDOA',…)` |
| M2: later-inline loop disabled | `test_should_write_one_item_for_an_inline_comment_added_after_its_review` |
| M3: whole-context cap deleted | `test_should_cap_the_whole_escalation_context_when_thirteen_flags_quote_full_diffs` — `21298 > 20000` |
| M4a: kind refusal deleted | `test_should_refuse_a_draft_story_pr_and_name_the_kind_when_the_merge_asks` |
| M4b: non-plan draft request check deleted | `test_should_refuse_cf101_when_a_story_pr_asks_for_a_draft` — `DID NOT RAISE` |
| M5a: total-quote cut deleted | `test_should_cut_the_joined_quote_at_the_total_bound_when_twelve_lines_are_long` |
| M5b: PO skill `draft: true` removed | `test_should_name_the_draft_fields_and_the_question_when_the_po_reads_the_plan_pr_section` |
| M6: old `CF208` sentence restored | `test_should_match_every_row_of_the_design_when_codes_are_listed` |

## AC re-check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.11-1 words in `text`, link in `ref` | PASS | five builders, `CUT_MARKER` at 4000, review body plus one item per inline comment keyed by comment id, answer carries `text`, schema `maxLength 4000` |
| 9.11-2 `AskUserQuestion` denied `CF208` | PASS | deny before write/holdout, seven rendered templates tested per Role, sentence names the DM route |
| 9.11-3 draft Plan PR assigned to the User | PASS | draft/assignee validated, Plan-only draft, ready before the approval head push, Story/Retro draft refused, PO skill pins `draft: true` + `user_github_login` |
| 9.11-4 Silver quotes code and recommends | PASS | per-flag quotes with line/quote bounds, whole context capped at 20,000, per-flag recommendation, two-flag test |

Record: counts 6140 / 1137 / 36 match the gates (the 6130 row is the earlier round, correctly kept).
Deferred list carries T12, T13 and the r2 L1 rows with owners. UAT `TC-9.11-01` is **NOT RUN**, not
`BLOCKED`, for the court + real GitHub App comment reason (`TC-9.11-01…md:8-19`, `test-plan.md`).

## Finding

| # | Severity | Finding |
| --- | --- | --- |
| F1 | Low (documentation) | `deferred-work.md` still carries the round-1 draft-merge blocker with evidence `high`: "the egress table has no `gh pr ready` row … Unblock: 9.12 adds the `gh pr ready` egress row and the merge marks a draft ready first" (last entry at `7d641b1`). Clause 14 added the row and `7d641b1` implements `ready_pr` + `_ensure_ready`, and the Story record already dropped its copy. The register entry is stale and tells 9.12 to redo shipped work; remove it before the Story is marked done. |

Accepted residual, no action: the wiki handler still readies any draft before merging, which M4's rule
would refuse; the record's `_body(None)` row marks that path unreachable because a wiki PR is never a
draft. Also, only the Story path is tested for the refuse-a-draft rule; Plan is tested for the ready
path, and Retro shares `_ensure_ready` but has no direct draft test.

## Merge

**Safe to merge.** No product defect, all four gates pass, every AC holds, and each fix is falsified by
its test. Remove the stale F1 register entry before the Story is marked done.
