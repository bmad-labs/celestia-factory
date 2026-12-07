# Builder report — Story 9.17, round-2 fix

Branch `feat/epic-9-reliability`, base `40e7e65a`. Triage `triage-9-17-r2.md`; sources
`review-blind-hunter-r2-s9-17.md`, `review-edge-cases-r2-s9-17.md`,
`review-verification-gap-r2-s9-17.md`, `report-verify-9-17.md`.

## Rows

| Row | Fix | Tests |
| --- | --- | --- |
| R2-17-1 | `_watch_escalations` reads the comments and writes their items first, then reads `issue_state`; a CLOSED issue writes `escalation.closed` after the last answer and drops the cursor | `test_should_write_the_answer_then_close_when_the_user_comments_and_closes_the_issue`; the existing close test now expects the comment read |
| R2-17-2 | `_escalate_silver` reuses only an issue an open record names; with every record closed it passes `issue=None`, so `_open_issue` mints a new issue. `_reopen_silver` passes `issue=None` when a record at that issue was closed with `issue closed on GitHub` | `test_should_open_a_new_issue_when_the_user_closed_the_silver_issue_before_the_next_sha`; the `FakeGitHub.open_issue` now numbers 77, 78, … |
| R2-17-3 | The same-SHA early return closes the other-SHA watched records first, so a retired close retries on the next grade; `_reopen_silver`'s watched early return does the same | `test_should_close_the_superseded_record_when_the_close_failed_and_the_grade_is_retried` (`FailFirstClose` record store) |
| R2-17-4 | `_reopen_silver` returns unless the closed record's outcome starts with `superseded by`; a merge or User close is not reopened | `test_should_not_reopen_a_silver_question_when_the_user_closed_its_issue` |
| R2-17-5 | `GitHubGhApi.issue_state` has a real-command test: argv and the upper-cased `state` parse | `test_should_read_the_issue_state_in_upper_case_when_the_watch_checks_it` |
| R2-17-6 | The reopen test asserts one more comment on issue 77 with the SHA in it, so a `comment_once` no-op mutant fails | `test_should_open_a_new_record_on_the_same_issue_when_a_superseded_sha_is_graded_again` |
| R2-17-7 | Spec AC 2 map names the renamed merge test; `open_silver_escalations` (no product caller) is deleted, its kind-filter test moved to `silver_escalations`; the watch docstring states the comment-then-state order; the proposal reads `Applied; final review open` and its checklist row says so | `test_should_name_only_the_silver_escalations_of_the_pr`; spec `:181`, proposal `:5,278` |

## Gates

1. `ruff format --check`: `1181 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `7133 passed in 450.80s`.
4. `node --test "installer/**/test_*.mjs"`: `tests 37`, `pass 37`, `fail 0`.

## Mutants (exported copy, each red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| Read `issue_state` before the comments and skip a CLOSED issue | `test_should_write_the_answer_then_close_when_the_user_comments_and_closes_the_issue` | red: no item, the unpack finds none |
| Restore the `mine[-1]` fallback for `latest` | `test_should_open_a_new_issue_when_the_user_closed_the_silver_issue_before_the_next_sha` | red: one issue, not two |
| Return on the same-SHA early return without the close | `test_should_close_the_superseded_record_when_the_close_failed_and_the_grade_is_retried` | red: no supersede row after the retry |

## Deviations and limits

- **`open_silver_escalations` is deleted.** The proposal's C4 row names it; the rule is now
  `silver_escalations` plus an inline `is_watched` filter. A detail correction to C4 is owed, with the
  `issue_state` rows (`04-egress-api/github.md:48`, `shared-domain.md` API list) the verifier already
  recorded.
- **The proposal's final-review row stays open.** The status now says `Applied; final review open`: the
  edits are in the tree, but no artifact shows the leader's approval, and the build cannot invent one.
- **Two round-2 lows are not triaged and not fixed.** An Agent's own `silver-review` record plus a
  runner grade still ask two questions (EC 5); a hand-close row for an Agent's record carries the
  opener's name (EC 6). Both need a decision on the Agent's `silver-review` kind, not a patch.
- **`TC-9.17-01` scenario 3 keeps the old licence wording** (`not in the lock file`); the case is not
  touched, and its pass condition does not read that text.
- **UAT untouched, still NOT RUN.** The leader runs it on `factory-lab`.
