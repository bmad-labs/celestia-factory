---
id: '9.11'
title: "The User's words reach the Agent"
status: 'done'
epic: '9'
review_loop_iteration: 4
baseline_commit: 'b1c6633'
deferred:
  - summary: 'A denied `AskUserQuestion` writes no `guard.alert`, by the leader decision: `P_ALERT.rule` has five values and none names a pane question, and the hook answer already carries `CF208`. An alert row would need a sixth value (contract change).'
    owner: 'contract change, not scheduled'
  - summary: 'An edited comment or review body keeps the item keyed by the comment or review id, so a re-read writes no second item and the Agent sees the words the first watch read. The reference stays the link, which shows the current body.'
    owner: 'accepted'
  - summary: 'A Plan PR assigns the User only when the PO passes `assignee` with the `user_github_login` it reads from `factory.toml`; an empty setting leaves the PR draft with no assignee. The schema treats the field as optional.'
    owner: 'accepted'
  - summary: 'AC3’s "question at the top" is proved by the PO skill text and the request shape, not by an executed `pr open`; the live court case `TC-9.11-01` scenario 3 is the execution proof and is NOT RUN (triage T13, accepted for this Story).'
    owner: '9.11 live court case'
  - summary: '`assignee` is checked for login shape only; an organisation or another user login still reaches `gh pr create`. Comparing it with `factory.toml`’s `user_github_login` is the remaining half of r1 F3 (r2 L1).'
    owner: '9.11 follow-up'
  - summary: 'A review id and a conversation-comment id share the `runner:user-review:<id>` prefix; a collision would drop one message. GitHub ids are globally unique in practice (r2 L1, theoretical).'
    owner: 'accepted'
  - summary: '`_body` turns a JSON `null` into the text `None`; the REST schema types the body as a string, so the branch is theoretical (r2 L1). The wiki handler’s ready call is unreachable because a wiki PR is never a draft.'
    owner: 'accepted'
---

# 9.11 The User's words reach the Agent

Source: `epics.md:2461-2480`. Requirements: FR-5, FR-17, FR-20, FR-33. Capability: CAP-11
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:147-155`). Findings J5, J6, J8, J24; RD-6.

As the User,
I want what I write on GitHub to reach the Agent that acts on it, and every question to reach me on GitHub,
So that no answer is lost and no question waits in a pane (FR-5, FR-17, FR-20, FR-33).

## Story

The watch read a comment's link and not its words, so the Delivery Manager asked the operator to paste
the User's answer (J5). The inbox answer copied `ref` and `summary` only, so even a record that held the
words could not hand them over. `AskUserQuestion` passed the guard, and the PO was taught to ask the
split question in its own pane (J6, J8). A Silver Escalation named each flag's path and no code, with the
generic sentence J24 recorded (issue #44).

This Story carries the words: `P_INBOX_ITEM.text` and `agent.inbox` answer `text` hold the User's
comment, review or issue body, cut at 4000 characters, with `ref` the link. `AskUserQuestion` is refused
`CF208` before any other check and writes no alert. The PO opens the split as a draft Plan PR assigned
to the User, its body read-back then `**The question**`, and waits for the `user-reply` item. A Silver
Escalation quotes each flag's changed lines and gives that flag its own next step. Clauses 11–13 of
`sprint-change-proposal-2026-12-04-epic-9-contracts.md` approved the contracts at `b1c6633`.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | the User comments on an Escalation, a Plan PR or a Silver PR, or files an issue | the inbox item carries the User's words in `text` and the link in `ref` | `epics.md:2469-2470` |
| 2 | an Agent calls `AskUserQuestion` | the `PreToolUse` hook denies it with `CF208` | `epics.md:2472-2473` |
| 3 | the PO has a split to approve | it opens the Plan PR as a draft with the read-back and the question at the top, assigned to the User | `epics.md:2475-2476` |
| 4 | a Silver grade | its Escalation quotes the code of each risk flag and gives a real recommendation | `epics.md:2478-2479` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_github_watch.py` — `test_should_carry_the_users_words_in_text_when_a_reply_item_is_written`; `test_should_write_no_text_when_the_reply_holds_no_words`; `test_should_cut_the_text_at_four_thousand_characters_when_the_words_are_longer`; `test_should_keep_every_word_at_the_cap_when_the_body_holds_exactly_four_thousand`; `test_should_carry_the_users_words_when_the_plan_reply_item_is_written`; `test_should_carry_the_review_body_in_text_when_the_user_reviewed`; `test_should_write_no_text_when_the_review_holds_no_body`; `test_should_carry_the_comment_words_when_the_silver_comment_item_is_written`; `test_should_carry_the_issue_body_in_text_when_the_issue_item_is_written`; `modules/talk/usecases/test_read_inbox_usecase.py` — `test_should_answer_the_users_words_in_text_when_a_reply_item_waits`; `test_should_leave_text_out_of_the_answer_when_the_item_holds_no_words`; `modules/talk/test_talk_controller.py` — `test_should_answer_the_users_words_when_a_reply_item_waits`; `shared/api/impl/test_github_gh_api.py` — the body assertion in `test_should_read_each_comment_with_its_author_time_and_url_when_the_issue_is_watched`, `test_should_read_the_comments_of_a_pull_request_when_the_watch_polls_it`, `test_should_read_the_reviews_of_a_pull_request_when_the_watch_waits_for_the_user`, `test_should_read_each_user_issue_with_its_title_time_and_excerpt_when_the_watch_polls` |
| 2 | `modules/guarding/usecases/test_check_tool_use_usecase.py` — `test_should_deny_cf208_and_report_nothing_when_the_agent_asks_the_user_a_question`; `shared/domain/rules/test_render_settings.py` — `test_should_match_the_pane_question_in_every_shipped_template_when_the_guard_is_rendered` (all seven templates) and the existing exact-hooks test |
| 3 | `modules/github_writes/usecases/test_open_pr_usecase.py` — `test_should_open_a_draft_plan_pr_assigned_to_the_user_when_a_split_is_asked`; `test_should_open_a_plan_pr_that_is_neither_draft_nor_assigned_when_no_split_is_asked`; `test_should_open_no_second_draft_pr_when_the_first_one_exists`; `shared/api/impl/test_github_gh_api.py` — `test_should_open_a_draft_pr_for_the_user_when_the_request_asks_for_one`; `test_should_open_no_draft_and_name_no_assignee_when_the_request_sets_neither`; the PO skill tests in `shared/files/repositories/test_po_skill_plan_approval.py` and `test_po_skill_next_plan.py` pin the text and fail on the old pane rule |
| 4 | `shared/domain/rules/test_silver_review.py` — `test_should_quote_each_flags_code_and_recommend_a_next_step_when_a_silver_escalation_opens`; `test_should_name_the_migration_check_when_the_flag_is_a_breaking_schema`; `test_should_leave_the_fence_out_when_the_escalation_has_no_code_for_a_flag`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_open_one_silver_review_escalation_when_the_grade_is_silver` asserts the quote and the recommendation |

## Implementation Notes

- **Types.** `IssueComment.body` and `PullReview.body` are the words the watch already fetched;
  `UserIssue.body` is the full issue body beside the summary `excerpt`. Each has a default, so every
  existing positional construction stays valid.
- **Adapter.** `github_gh_api.issue_comments`, `.pull_comments`, `.pull_reviews` and `.user_issues` parse
  the `body` field of the reads the design already names; no second read is added.
- **Cap.** `github_watch.user_words(body)` strips, keeps the line breaks, and cuts at `WORDS_LIMIT`
  (4000, `P_INBOX_ITEM.text.maxLength`). `_words` adds `text` only when the body holds words; an empty
  body leaves the optional field out. The builders key their request ids on the comment, review or issue
  id as before, so a body edit writes no new item.
- **Answer.** `InboxItem.text` is optional, copied from the record, and `to_data` adds the key only when
  it is present, so the answer validates against the closed item schema.
- **Deny.** `CheckToolUseUseCase.execute` checks `AskUserQuestion` before the write and holdout branches
  and answers `HookDecisionResponse.denied(ErrorCode.PANE_QUESTION_DENIED)` without `_report`: the answer
  carries `CF208`, and `P_ALERT.rule` has no value for it. The seven shipped `PreToolUse` matchers now
  name `AskUserQuestion`, as `hooks.md:33` states; without that the hook would never run for the tool.
- **Draft PR.** `OpenPullRequestRequest` reads optional `draft` and `assignee`; `OpenPrUseCase` passes
  them to `NewPullRequest`; `GitHubGhApi.open_pr` appends `--draft` and `--assignee <login>` only when
  set. The retry path is unchanged: `find_pr` answers the open PR and no second create runs.
- **Silver.** `_grade` builds the `quotes` map once and hands it to both `_ask_silver` and
  `_escalate_silver`, so the PR comment and the Escalation quote the same lines. `escalation_context`
  numbers each flag, fences its code (`quoted`, `QUOTE_LINES` 12), and prints `recommendation(flag)`:
  `always-review`, `unplanned-dependency`, `major-upgrade`, `breaking-schema`, `breaking-api`,
  `loosened-quality` and `weakened-test` each have their own sentence.
- **PO skill.** The pane question is withdrawn at every site: the Boot re-open step, `## Plan`,
  `### The Plan PR`, the seven-step approval loop and `### The next unit's plan`. The PO opens the draft
  Plan PR with `summary` the read-back and `body` starting `**The question**`, passes `draft: true` and
  `assignee` from `factory.toml`'s `user_github_login`, and waits for the `user-reply` item's `text`.
  The record's `where` is the comment link, not a pane turn.
- **Catalog.** `tools/render_agent_commands.py` rewrote `shared/domain/rules/agent_command_catalog.py`
  from `_api.json`, so `celestia pr open --help` lists `draft` and `assignee`. `--check` is clean.
- **Edit guard (T1).** `_append_item`, `_append_plan_item` and `_report_silver` check
  `find_by_request_id` before `append`, as `_watch_issues` does. The first record wins when only the body
  changed: the item is the pointer plus the words at first read, `ref` opens the current text, and the
  cursor still advances instead of raising `CF104` and wedging the loop.
- **Draft merge (T2).** `PullRequestState.is_draft` reads `isDraft`; `GitHubApi.ready_pr` calls
  `gh pr ready <n>`; `_ensure_ready` marks a draft ready before `_merge_pr` and `_merge_story_pr` merge.
- **Quote bounds (T3).** `quoted` cuts each line at `QUOTE_LINE_CHARS` (200) and the whole quote at
  `QUOTE_CHARS` (1500), so one 300 KB minified line cannot overflow the Escalation or the PR comment.
- **Request types (T4).** `from_params` refuses a non-boolean `draft` and an `assignee` that is not one
  GitHub login, each with `CF101` naming the field.
- **Skill contradiction (T5).** The Plan section now says "in the draft Plan PR that adds a work unit",
  and the test asserts it.
- **Role path (T6, M6).** `CF208` reads "the Plan PR for a split, or an Escalation the Delivery Manager raises".
- **DM skill (T7).** `user-review` and `user-issue` items are read from `text`; `ref` is the link.
- **Inline comments (T8).** `pull_reviews` reads the REST reviews page (the design's row), whose numeric
  id lets `_inline_bodies` read `review_comments` and fold those bodies into the `user-review` text.
- **Cut marker (T9).** A body past 4000 ends with `…` inside the cap.
- **Every template (T10).** A test renders each `runtime/settings/*.json`, asserts its `PreToolUse`
  matcher names `AskUserQuestion`, and runs the guard with that template's own `env`.
- **Two flags (T11).** A usecase test grades a PR that adds a dependency in `pyproject.toml` and
  `uv.lock`, and asserts both quotes and two recommendations in the Escalation.

## Verification

Branch `feat/9-11-user-words`, base `b1c6633`.

**Red before the fix.** The first test was written against the pre-change tree:

```text
FAILED runtime/celestia/shared/domain/rules/test_github_watch.py::test_should_carry_the_users_words_in_text_when_a_reply_item_is_written
E       TypeError: IssueComment.__init__() takes 5 positional arguments but 6 were given
```

A second red came from the rule itself: with `IssueComment.body` in place and the builder unchanged, the
item held no `text` and the same test failed on `item.fields["text"]`; the change then added the field.
The PO text tests also failed against the old skill (`"Open no Plan PR"`, `"in your own pane"`), which is
the old rule they encoded.

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6107 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.11-1 | PASS — `text` holds the words and `ref` the link on reply, Plan reply, review, Silver comment and issue; the answer carries `text`; the cap is 4000; empty bodies leave it out |
| 9.11-2 | PASS — `AskUserQuestion` answers the `CF208` deny, writes no alert, and every shipped matcher names the tool |
| 9.11-3 | PASS — the draft, assignee, read-back-then-question text, retry and the draft's ready step before merge are unit-proved; the live body is `TC-9.11-01` scenario 3 (NOT RUN) |
| 9.11-4 | PASS — each flag's code is fenced and each flag carries its own next step; two flags quote twice |

**Fix round 1** (`triage-9-11-r1.md`): T1–T11 fixed, T12/T13 accepted. The red proof per row is in
`report-build-9-11.md` `## Fix round 1`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6130 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**Fix round 2** (`triage-9-11-r2.md`): P1–P3 and M1–M6 fixed, L1 accepted. The per-row mutation proof
is in `report-build-9-11.md` `## Fix round 2`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6140 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**Fix round 3** (`triage-9-11-r3.md`): Q1–Q9 fixed. A stored `CF501`/`CF502` refusal is retryable; a
draft Story PR is refused before the `done` commit and the run returns to `claimed`; the ready/retry test
reads the remote head; inline comments are one `pulls/<n>/comments` read per PR, cursor at `now`, one
item per comment keyed `review-comment:<id>` with the discussion permalink, a 3-try cap and one health
row; the Silver context and PR comment are capped at flag boundaries and 65 000. Per-row mutation proof
is in `report-build-9-11.md` `## Fix round 3`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6145 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**UAT:** live court `tests/uat/run/2026-12-05-02/` — **PARTIAL**. Scenario 1 PASS: the DM item
`runner:user-reply:7421421756` holds `text` exactly `yes, approve the merge; keep the dependency bump`,
with the issue comment URL in `ref`, one item after re-reads, and the DM transcript quotes it. Scenario 2
PASS: `CF208` denies with no `guard.alert`. Scenario 3 PASS: Plan PR #52 `isDraft: true`, assigned to the
User, body read-back → gaps → question, and it merged with `approved_by`. Scenario 4 **BLOCKED**: no
`grade.pr` and no Silver issue, because `coverage-changed-lines` was red from the `quality_app.py:223`
stdout/stderr defect that Story 9.12 fixes; PR #54 was validated green but graded Bronze. The case's
scenario-2 environment line, spool path and `records tail` refusal are case defects (recorded in the
run's `summary.md`). A fifth finding: the DM never delivered a verdict request to the Review Lead (one
logged pane nudge), which is 9.5's.

A second attempt after 9.12 merged, `tests/uat/run/2026-12-05-03/`, is also **BLOCKED** on scenario 4:
the 9.12 coverage fix works (`coverage-changed-lines` success), but a real `factory-quality/duplication`
red (`5.32121 > 5.30224`) made the grade Bronze, so no Silver Escalation existed to read. The DM sent the
Story back (`run set claimed`, lab_loop 1) and **no Dev session launched**, through the reconcile loop and
a runner restart; a defect outside this Story (fix branch `fix/reconcile-claimed`). The DM block item and
the `CF304` refusal both carried the check name and its head/tail, so 9.12's carrier works.

**Not proven:** the live GitHub round trip (a real `gh` body parse, a real App comment, a real `gh pr
ready`), a real court acting on the words, and the inline-comment read against real review data.

## Review Triage Log

| Finding | Verdict | Evidence |
| --- | --- | --- |
| T1 edit wedges the watch | Fixed | guard in the three builders; edit tests for reply, Plan and Silver advance the cursor |
| T2 draft PR cannot merge | Fixed | `is_draft`, `ready_pr`, `_ensure_ready`; merge fake refuses a draft until ready |
| T3 quote has no character cap | Fixed | `QUOTE_LINE_CHARS` 200, `QUOTE_CHARS` 1500; 300 KB line test |
| T4 `draft`/`assignee` unvalidated | Fixed | `_draft`/`_assignee`; CF101 names the field; four malformed cases |
| T5 PO skill contradiction | Fixed | "in the draft Plan PR"; test updated |
| T6 CF208 names a PO-less command | Fixed | new design sentence; hook test reads the constant |
| T7 DM skill reads GitHub | Fixed | `text` read on both item kinds; skill tests pin it |
| T8 inline review comments unread | Fixed | REST reviews read, `review_comments`, `PullReview.inline`; one-inline test |
| T9 silent cut | Fixed | `CUT_MARKER` inside 4000; 4001 test asserts it |
| T10 deny tested at one Role | Fixed | every rendered template test, `dev` included |
| T11 one flag proven | Fixed | two-flag usecase test with both quotes and two recommendations |
| T12 UAT NOT RUN | Accepted | the case names the missing court and real App comment; owner 9.11 live court case |
| T13 question-at-top only in text | Accepted | deferred row; live case scenario 3 is the execution proof |
| P1 inline fault loses words | Fixed | `_inline_comments` returns `None`, the review is skipped and the cursor holds at it; fault/retry test |
| P2 ready after the approve push | Fixed | ready runs before `_approve`; ready-fails-then-retry test |
| P3 hollow edit-guard tests | Fixed | cursor and fixture both at `NOW`; deleting each guard fails its test |
| M1 node-id key changed | Fixed | `PullReview.id` is `node_id`, `numeric_id` for inline reads; API and old-key tests |
| M2 later inline comment lost | Fixed | one item per inline comment keyed by comment id; later-comment test |
| M3 context over 20 000 | Fixed | `CONTEXT_CHARS` cap; 13-flag test |
| M4 draft of any kind readied | Fixed | only a Plan PR is readied; Story/Retro refused and named; both tests |
| M5 untested branches and text | Fixed | fault test, PO skill pin, quote-bound tests |
| M6 CF208 names no DM route | Fixed | clause 16 sentence; sync test |
| L1 residual low items | Accepted | deferred rows with owners |
| Q1 transient refusal replayed | Fixed | `_outcome_of` skips every `Status.FAILED` code; canonical-id retry test |
| Q2 draft Story refused after the push | Fixed | ready check before `_done_commit`, `_hand_back`; head and run-state assertions |
| Q3 ready-order test tautology | Fixed | remote `origin/plan/<slug>` read after the failure |
| Q4 history re-announced | Fixed | inline cursor seeds at `now`; history test |
| Q5 unbounded inline retry | Fixed | 3-try cap, one health row, process skip; 4-loop test |
| Q6 inline key namespace | Fixed | `review-comment:<id>`; key and API tests |
| Q7 context cut mid-flag | Fixed | flag-boundary cut with `… and N more`; 13-flag test |
| Q8 comment cap and inline ref | Fixed | 65 000 cap, `#discussion_r<id>`, `ValueError` catch; tests |
| Q9 record text and T12 owner | Fixed | record quotes clause 16 and names the owner |
