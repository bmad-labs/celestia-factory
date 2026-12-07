# Verifier report — Story 9.17 (final)

Story: `spec-9-17-every-user-answer-is-heard-and-each-question-is-asked-once.md`.
Code head: `7e470e15` (`fix(9-17): hear the last answer and keep one Silver question`).
Round-2 triage: `triage-9-17-r2.md`. Builder: `report-builder-9-17-fix2.md`.
Method: pristine `git archive 7e470e15` for code gates and mutants; the design rows were checked in
the working tree, where they were added after the commit. The archive was removed.

Verdict: **PASS**. R2-17-1…7 are closed, the gates pass, the three mutants are red, and the design
detail is applied. UAT is NOT RUN; the final journey covers the live behavior.

## 1. Gates

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1181 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `7133 passed in 463.68s`, exit `0` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match `report-builder-9-17-fix2.md:21-24`.

## 2. Round-2 rows

| Row | Evidence | State |
| --- | --- | --- |
| R2-17-1 comments before state | `_watch_escalations` reads comments at `watch_github_usecase.py:167`, writes the items, then reads `issue_state` at `:185`; `CLOSED` writes `escalation.closed` with `ISSUE_CLOSED` and drops the cursor at `:203`. `test_should_write_the_answer_then_close_when_the_user_comments_and_closes_the_issue` sees one `user-reply` and one close | closed |
| R2-17-2 User-close new issue | `_escalate_silver` reuses only an issue an open record names (`execute_request_usecase.py:633`); `_reopen_silver` passes `issue=None` when `_user_closed` (`:685`). `test_should_open_a_new_issue_when_the_user_closed_the_silver_issue_before_the_next_sha` sees two issue events, the newest on 78, and no comment on 77 | closed |
| R2-17-3 close retry | The same-SHA early return closes the other-SHA watched records first (`:629`); `_reopen_silver`'s watched branch does the same (`:674-675`). `test_should_close_the_superseded_record_when_the_close_failed_and_the_grade_is_retried` writes the supersede on the retry and one comment only | closed |
| R2-17-4 reopen gate | `_reopen_silver` returns unless the closed outcome starts with `superseded by` (`:681`). `test_should_not_reopen_a_silver_question_when_the_user_closed_its_issue` opens no new record and comments nothing | closed |
| R2-17-5 real `issue_state` test | `test_should_read_the_issue_state_in_upper_case_when_the_watch_checks_it` pins argv `gh issue view 60 --json state --repo acme/shop` and `CLOSED` (`test_github_gh_api.py:386`) | closed |
| R2-17-6 reopen ask | `test_should_open_a_new_record_on_the_same_issue_when_a_superseded_sha_is_graded_again` now asserts two comments on 77 and the SHA in the newest (`:4490-4510`) | closed |
| R2-17-7 docs | Spec AC 2 names `test_should_close_every_silver_issue_of_the_pr_when_it_merges` (`spec:181`); `open_silver_escalations` is deleted (`escalation.py`); the watch docstring states comment-then-state; the proposal reads `Applied; final review open` (`:5`, `:278`) | closed |

## 3. Falsification

One exported copy, three mutants, three named tests. Each failure matches the intended mutation; the
copy was removed.

| Mutant | Test | Observed |
| --- | --- | --- |
| Read `issue_state` before the comments and skip a CLOSED issue | `test_should_write_the_answer_then_close_when_the_user_comments_and_closes_the_issue` | red: `ValueError: not enough values to unpack (expected 1, got 0)`, no item |
| Restore the `mine[-1]` fallback for `latest` | `test_should_open_a_new_issue_when_the_user_closed_the_silver_issue_before_the_next_sha` | red: `assert 1 == 2` issue events |
| Return on the same-SHA early return without the close | `test_should_close_the_superseded_record_when_the_close_failed_and_the_grade_is_retried` | red: `assert [] == ['superseded by 04227d41a84c']` |

## 4. Design and contract

- C1–C3 remain in the tree: three `board_owner` board rows, the `modules.md:229` `0` skip, and the
  shared-`issue` sentence in `P_ESCALATION_OPENED.schema.json` and `escalation.opened.md`.
- The `issue_state` design detail is applied in the working tree, after `7e470e15`: one egress row at
  `04-egress-api/github.md:49` (`gh issue view <n> --repo <r> --json state`) and one method in the
  `GitHubApi` list at `shared-domain.md:132` (`issue_state(n)`). The commit itself changes no design file.
- `check_gh.py` on the worktree: `commands 35, subcommands 18, problems 0`; the new row is the 35th.
- No new record kind: `_catalog.json` still has 101 kinds, and `7e470e15` changes no `designs/` or
  schema file. The fix reuses `escalation.closed` with `ISSUE_CLOSED`.
- The proposal status is `Applied; final review open`: the clauses are in the tree, the leader's
  approval is not recorded. This is accurate, not an omission.

## 5. Limits

- Issue reuse for a new Silver SHA relies on the watch having written `ISSUE_CLOSED`. A grade that runs
  between a hand-close and the next watch loop can still reuse the just-closed issue; the new record
  then closes on the next loop. The journey watches the live path.
- Two round-2 lows stay accepted, not fixed (`report-builder-9-17-fix2.md:42-44`): an Agent's own
  `silver-review` record plus a runner grade can ask two questions, and a hand-close row for an Agent's
  record carries the opener's name. Both need a kind decision, not a patch.
- A PR that merged before the round-1 close path is not re-scanned; its legacy issues close by hand.

## 6. UAT

`tests/uat/testcases/TC-9.17-01-every-user-answer-is-heard-once.md` is unchanged and still `NOT RUN`
in `tests/uat/test-plan.md:645`. The final journey covers the live behavior, as the leader decided;
the separate case is not run. The `gh pr view` pre-flight still needs the guest and an Agent-like
App-token session; the guard allows `view` through `gh_write_command.READ_SUBCOMMANDS["pr"]`.
Scenario 3 keeps the older `not in the lock file` wording; its pass condition does not read that text.

## 7. Unverified

- Live behavior of every AC on the court; the journey is the observation.
- The App token's `gh pr view` read and the org board.
- The hand-close race in section 5.
