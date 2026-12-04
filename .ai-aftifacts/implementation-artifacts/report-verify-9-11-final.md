# Verify report — Story 9.11, final confirmation

Object: `feat/9-11-user-words`, head `cb1a22a`, base `6d9e69c`; the round-3 fix is `cb1a22a`.
Verdict: **PASS** on gates and ACs; one Medium design-sync finding (F1). No product defect found.

Gates ran on a pristine `git archive cb1a22a` export at `/tmp/verify-9-11-final`; mutations ran in a
copy at `/tmp/verify-9-11-final-mut`. No product file, design file, record or test was edited; no VM,
merge or push was started.

## Gates (on `cb1a22a`)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted — PASS |
| 2 | `ruff check` | All checks passed — PASS |
| 3 | `pytest` | **6145 passed, 0 failed** — PASS (matches the record) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail — PASS |

Design checks: `tools/check_api.py` 47 methods / 280 negative cases / 0 problems; `tools/check_gh.py`
33 commands / 17 subcommands / 0 problems; `tools/render_agent_commands.py --check` clean. PASS.

## Triage Q1–Q9

| Id | Verdict | Evidence |
| --- | --- | --- |
| Q1 canonical retry | PASS | `RETRYABLE` holds every `Status.FAILED` code plus `PLAN_INVALID` (`execute_request_usecase.py:167-170`); `_outcome_of` skips those refusals (`:384-401`). The canonical-id test calls the same `_request(...)` twice and asserts two ready events then the merge; replaying `CF501` fails it |
| Q2 Story draft before the done commit | PASS | draft check before `_done_commit`, with `_hand_back` on refusal (`execute_request_usecase.py:1074-1083`); no `_ensure_ready` remains in `_merge_story_pr`. Test asserts the remote head is unmoved and the run's last state is `claimed`; moving the check after the commit fails it |
| Q3 head assertion proves the order | PASS | the test reads `origin/<head_branch>` after the ready failure and compares it with the pre-failure head (`test_execute_request_usecase.py:642-655`); moving ready after `_approve` moves that remote head and fails |
| Q4 no history on upgrade | PASS | `_inline_since` seeds at `now` on the first read (`watch_github_usecase.py:422-424`); seeded-history test writes only the review item; seeding at the epoch fails it |
| Q5 retry cap + health row | PASS | `INLINE_RETRY_CAP = 3`, one `github-inline:<pr>` health row, then a process-wide skip (`:61,422-440`); four-loop test asserts 3 reads, one row and the review item |
| Q6 `review-comment:` key, no silent `()` | PASS | `inline_comment_item` keys `runner:user-review:review-comment:<id>` and uses the comment permalink (`github_watch.py:245-260`); the old review-id inline read is gone, so no numeric/id parse drops the words. Key test fails when the prefix is removed |
| Q7 flag-boundary cut | PASS | `escalation_context` keeps whole flag blocks up to 20 000 and ends `… and N more` (`silver_review.py:99-126`); the test uses a literal 20 001 check, 13 flags, 8 fences and the recommendation. Removing the cap fails it |
| Q8 comment cap, discussion ref, `ValueError` | PASS | `COMMENT_CHARS = 65_000` caps the PR body (`silver_review.py:29,95-101`); `pull_inline_comments` reads `pulls/<n>/comments`, keeps `html_url` (the `#discussion_r<id>` link) and `_inline` catches `(FactoryError, ValueError)` (`watch_github_usecase.py:430`). 44-flag, ref and bad-page tests each fail when their fix is removed |
| Q9 record | PASS | the record quotes the clause-16 sentence (`spec…md:111`) and T12 has owner `9.11 live court case` (`:15,211`) |

## Mutations (each applied in the copy, each reverted)

| Fix removed | Test that failed |
| --- | --- |
| Q1: `RETRYABLE` back to `PLAN_INVALID` only | `test_should_leave_the_head_at_the_record_when_ready_fails_so_a_retry_merges` — stored `CF501` replayed, no second outcome |
| Q2: draft check moved after `_done_commit` | `test_should_refuse_a_draft_story_pr_and_name_the_kind_when_the_merge_asks` — remote head moved past `world.head` |
| Q3: ready moved after `_approve` | same test — remote head `746ac8…` became `baf469…` |
| Q4: inline cursor seeded at the epoch | `test_should_report_no_historical_inline_comment_when_the_first_read_seeds_now` |
| Q5: `INLINE_RETRY_CAP = 10**9` | `test_should_open_one_health_row_and_stop_reading_when_the_inline_fault_repeats` |
| Q6: `review-comment:` prefix removed | `test_should_write_one_review_item_and_one_for_its_inline_comment` |
| Q7: context cap removed | `test_should_cut_the_context_at_a_flag_boundary_when_thirteen_flags_overflow` |
| Q8a: PR-comment cap removed | `test_should_cap_the_pr_comment_when_forty_four_flags_quote_full_diffs` |
| Q8b: inline `ref` back to the PR URL | `test_should_write_one_review_item_and_one_for_its_inline_comment` — ref assertion |
| Q8c: `ValueError` not caught | `test_should_cap_an_inline_body_and_catch_a_value_error_when_the_page_is_bad` — the error escapes |

Q9 is record-only; the record grep above verifies it. All ten product mutations turn their named test red.

## AC re-check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.11-1 words in `text`, link in `ref` | PASS | five builders, `CUT_MARKER` at 4000, review body plus one item per inline comment keyed `review-comment:<id>` with the `#discussion_r<id>` link, answer carries `text`, schema `maxLength 4000` |
| 9.11-2 `AskUserQuestion` denied `CF208` | PASS | deny before write/holdout, seven rendered templates per Role, sentence names the Delivery Manager route |
| 9.11-3 draft Plan PR assigned to the User | PASS | draft/assignee validated, Plan-only draft, ready before the approval head push, draft Story refused before the done commit and handed back to `claimed`, PO skill pins `draft: true` + `user_github_login` |
| 9.11-4 Silver quotes code and recommends | PASS | per-flag quotes with line/quote bounds, context cut at a flag boundary under 20 000 with `… and N more`, PR comment capped at 65 000, per-flag recommendation |

Record: counts 6145 / 1137 / 36 match the gates. Deferred list has 7 rows with owners (T12/T13, the
r2 L1 rows, the accepted guard.alert row). UAT `TC-9.11-01` is **NOT RUN**, not `BLOCKED`, for the
court + real GitHub App comment reason (`TC-9.11-01…md:8-9`), and the r2 stale draft-merge register entry
is gone from `deferred-work.md`.

## Finding

| # | Severity | Finding |
| --- | --- | --- |
| F1 | Medium (design sync) | `cb1a22a` adds `GitHubApi.pull_inline_comments` and a watch read of `gh api repos/<r>/pulls/<n>/comments --paginate`, but the design package does not name either: `designs/01-project-structure/shared-domain.md:132` omits `pull_inline_comments(n)`, and `designs/04-egress-api/github.md:47` (Watch PRs) still lists only `gh pr view --json comments` and `pulls/<n>/reviews`. Clause C13 approved the `body` fields only. Under the repo rule that code must not diverge from the design, add a clause (or a design correction) naming the read and the method before the Story closes. No runtime defect: the command is already in the egress table as the review-thread lookup, and its parser is tested. |

Accepted residual, no action: only the Story path is tested for the refuse-a-draft rule (Plan is tested
for the ready path; Retro shares `_ensure_ready`), and the wiki handler still readies any draft, which
the record marks unreachable because a wiki PR is never a draft.

## Merge and UAT

**Safe to merge and run its UAT.** All gates pass, every AC holds, and each Q fix is falsified by its
test. F1 is a design-package sync item, not a runtime defect; add the clause in the same handoff so code
and design stay in step.
