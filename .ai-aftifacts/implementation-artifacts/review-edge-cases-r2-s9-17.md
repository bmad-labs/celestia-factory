# Review — Edge Cases Hunter, Story 9.17, round 2

Fix diff `13325e9e...af45f4e0` on `feat/epic-9-reliability`, read at `af45f4e0`. The range also
carries Story 9.15 and 9.18 commits; only `af45f4e0` touches the 9.17 files, so the reviewed diff is
that commit. Lens: list the reachable paths that lack handling. Only the round-1 rows are in scope.
No edits. Three probes ran in `/tmp/s917r2probe` and the folder is removed.

Context read: `review-edge-cases-r1-s9-17.md`, `triage-9-17-r1.md`, `report-builder-9-17-fix1.md`,
the r1 corner list, `escalate_silver` / `reopen_silver` / `close_superseded` /
`close_silver_escalations` / `watch_escalations` / `close_merged_silver`, the escalation entity
and rules, `open_escalation_usecase`, `comment_once`, `jsonl_record_repository.append`,
`risk_flags._package_name` and `_licence`, the new and changed tests.

## Verdict

FAIL. No high. Three medium, four low. Two mediums are new gaps the fix creates or leaves in its own
heal paths: a hand-closed issue is reused for the next SHA, and the ask-then-close order has no retry
for the close. The third medium is the User reply the state-first watch drops. R1-17-1, -2, -3, -5,
-6, -7, -8 are closed on their named cases. No high: no AC is broken unconditionally.

## What was checked

- Every hunk of `af45f4e0`, every call site of `silver_escalations`, `open_silver_escalations`,
  `_escalate_silver`, `_reopen_silver`, `_close_superseded`, `_close_silver_escalations`,
  `_close_merged_silver`, `_watch_escalations`, `issue_state`, `_comment_issue`, `comment_once`.
- **Probe A** (removed): `_first_silver_grade`, then a close record for the first question with
  outcome `issue closed on GitHub`, then a grade at the second SHA. Observed: record issues `(77,
  77)`, no new issue, and a second comment posted to issue 77 — the closed issue.
- **Probe B** (removed): `_first_silver_grade`, an `escalation.opened` seed at the second SHA (the
  ask that landed before a close failed), then the grade. Observed: `escalation.closed == []` and two
  open records, both at issue 77. The earlier record never closes.
- **Probe C** (removed): a User comment at `ANSWER`, cursor one minute earlier, `issue_state=CLOSED`.
  Observed: `asked == []`, `inbox == []`, outcome `issue closed on GitHub`. The fresh reply is not read.
- Targeted pytest: `test_escalation.py`, `test_risk_flags.py`, `test_watch_github_usecase.py`,
  `test_open_escalation_usecase.py` = 155 passed; `test_execute_request_usecase.py -k
  "silver or refused or superseded or merge"` = 96 passed. The four gates were not re-run.

## Findings

### 1. [medium] A Silver issue the User closed by hand is reused for the next SHA; the question lands on the closed issue and the watch closes it at once

- **Changed surface:** `_escalate_silver` (`execute_request_usecase.py:628`) asks on
  `latest = earlier[-1] if earlier else (mine[-1] if mine else None)`. `mine` is every runner Silver
  record, closed or not (`silver_escalations`, `escalation.py:115`), so a record the watch closed with
  `issue closed on GitHub` still supplies its issue. `_reopen_silver` does the same at `:666`
  (`previous = at_sha[-1]`, `issue=previous.issue` at `:683`). `_comment_issue`
  (`open_escalation_usecase.py:101-119`) posts through `comment_once`, which never reads state.
- **Trigger (probe A):** grade at SHA A, User closes issue 77 by hand, watch closes the record; the
  head moves and the DM grades SHA B.
- **Consequence:** the new question is posted as a comment on the closed issue 77; no new issue is
  opened. The next watch tick reads `issue_state(77) == CLOSED`, writes `issue closed on GitHub`, and
  ends the watch (`watch_github_usecase.py:171-183`). The DM sees `done` for the grade and the User
  never sees the new question — the "answer into a void" the Story targets. AC 2's "one issue" holds;
  its purpose does not. The `_reopen_silver` path reaches the same state on a re-grade at a SHA whose
  issue was closed by hand.
- **Disposition:** `patch`. Reuse an issue only when it is still open: keep `earlier` (watched) as the
  reuse set, and open a new issue when the newest record was closed by `issue closed on GitHub` (or
  read `issue_state` before the comment). Do not reopen on a closed issue.

### 2. [medium] The ask-then-close order has no retry for the close: a failed close leaves two open Silver records for one PR forever

- **Changed surface:** `_escalate_silver` asks (`:630-651`), then `_close_superseded(earlier, ...)`
  (`:652`). The next call early-returns when any watched record is at the requested SHA
  (`:624-626`): `if any(escalation.sha == request.sha for escalation in earlier): return`.
  `_reopen_silver` has the same shape (`:664`, `:686-690`). The close's append is a separate durable
  write (`jsonl_record_repository.append`); a fault or a process kill between the ask append and the
  close append leaves the earlier record open.
- **Trigger (probe B):** the ask record at SHA B is written; the `escalation.closed` append for SHA A
  fails or the process dies. The retry grades B, sees B watched, and returns.
- **Consequence:** two watched Silver records on one PR, both at issue 77; the earlier question stays
  answerable and the DM can act on an answer to the superseded SHA. The merge close still closes both
  issues, so it heals only at merge. This is a regression against the pre-fix loop, which re-ran the
  close for every other SHA on a retry.
- **Disposition:** `patch`. Close before the early return as well (idempotent by request id), or make
  the early return close the other-SHA records first, or append the close records as part of the same
  retryable step and re-check them before returning.

### 3. [medium] A User reply newer than the cursor is dropped when the User closes the issue

- **Changed surface:** `_watch_escalations` reads `issue_state` first (`watch_github_usecase.py:165`)
  and on `CLOSED` writes the close and `continue`s (`:171-183`) before `issue_comments` (`:185`). The
  new test pins the order: `test_watch_github_usecase.py:357-373` seeds a comment and `CLOSED`, then
  asserts `github.asked == []`.
- **Trigger (probe C):** the User posts an answer, then closes the issue before the next tick.
- **Consequence:** the reply is never read, no `user-reply` item is written, and the record closes as
  `issue closed on GitHub` — the answer is lost and the DM acts on nothing. The Story's own goal
  ("each answer is heard") fails in this corner.
- **Disposition:** `patch`. On `CLOSED`, read the comments once before closing and deliver any fresh
  User reply with its close; or read comments first and use `issue_state` only to end the watch after
  the last comment is handled.

### 4. [low] A failed close of an already-superseded issue is never retried once the watched record closes

- **Changed surface:** `_close_silver_escalations` (`execute_request_usecase.py:1483-1497`) and
  `_close_merged_silver` (`watch_github_usecase.py:234-256`) `continue` on a `close_issue` fault,
  which skips only the record write. The watch backstop's `prs` set holds watched records only
  (`:213-220`), and `_answer_merged` never re-runs the close.
- **Trigger:** one transient `gh` fault on the legacy issue 84, then issue 89 closes and its record
  closes in the same loop.
- **Consequence:** the PR leaves `prs` with no watched record, so no path retries issue 84; it stays
  open after the merge — the R22 line again, under a fault. Narrow, but the backstop claims to heal.
- **Disposition:** `patch` (low). Retry a PR while any of its Silver records has an issue not known
  closed, or record the failure as a health problem the sync retries.

### 5. [low] An Agent-opened Silver escalation and the runner's Silver grade produce two Silver questions for one PR

- **Changed surface:** `silver_escalations` filters `opener == RUNNER` (`escalation.py:115-127`), and
  `_escalate_silver`'s `latest` is runner-only. With an Agent's Silver record and no runner record,
  `latest` is `None` and `_escalate_silver` opens a new issue.
- **Trigger:** the DM opens `escalation_kind: silver-review` through `agent.escalation.open` (the
  catalog allows it from three roles, `agent_command_catalog.py:681,725`), then the runner grades the
  PR Silver.
- **Consequence:** two Silver questions on two issues for one PR, both watched; the User is asked
  twice, and the Agent's issue is never closed by the merge (by design for R1-17-3). Low, because it
  needs the manual Agent escalation; r1 accepted leaving that record to its opener, not the duplicate
  ask.
- **Disposition:** `patch` (low). Reuse the Agent's open Silver issue for the runner's ask, or refuse
  the Agent's `silver-review` kind and point it at the grade.

### 6. [low] The watch writes a close record in the opener's name for a hand-close the runner observed

- **Changed surface:** `watch_github_usecase.py:175-181` calls
  `closed_record(escalation, escalation.opener, "issue closed on GitHub", ...)`. For an Agent-opened
  escalation the row's `agent` is the Agent, though the runner wrote it.
- **Trigger:** the User closes any watched issue an Agent opened.
- **Consequence:** the log says the opener closed an escalation it did not close; a reader of
  `record.agent` (an audit, `celestia status`) is misled. The new test pins it
  (`test_watch_github_usecase.py:370` asserts `closed.agent == OPENER`).
- **Disposition:** `patch` (low). Write the row as `RUNNER` and name the opener in the outcome, or add
  a `by: user` field the schema allows.

### 7. [low] `open_silver_escalations` is now dead in production (deletion)

- **Removed surface:** the diff replaced every production caller with `silver_escalations`
  (`execute_request_usecase.py:93,623,662,1484`; `watch_github_usecase.py:26,235`).
  `open_silver_escalations` stays (`escalation.py:129-131`) with only tests as callers.
- **Consequence:** a rule function with no product caller reads as live API; a future reader may
  assume something still filters through it.
- **Disposition:** `patch` (low) or `accept`. Delete it, or keep it only if a design document names it
  (none does).

## Claim check

- **`report-builder-9-17-fix1`, R1-17-1 "the issue falls back to the newest Silver record, so a refused
  ask retries on one issue":** true for a refused ask. Falsified as a guarantee by finding 1: the
  fallback also reuses a record whose issue was closed by hand. Confidence high.
- **`report-builder`, R1-17-1 "the retry asks on the same issue again":** true; the retry writes no
  second comment and no second record (probe A/C). Verified.
- **`_reopen_silver` docstring "one PR still has one open question":** falsified by finding 2 and by
  finding 5. Confidence high.
- **`_escalate_silver` docstring "a refused ask closes nothing, so the retry asks on the same issue
  again":** verified (`test_should_keep_one_issue_when_the_silver_ask_is_refused_and_retried`). The
  mirror case (the ask lands, the close fails) is finding 2.
- **`_close_silver_escalations` docstring "Close every Silver issue of the PR":** verified for the
  legacy pair (`test_should_close_every_silver_issue_of_the_pr_when_it_merges`,
  `test_should_close_every_silver_issue_when_the_pr_merged_including_a_superseded_one`). Falsified
  under a fault by finding 4. Confidence medium.
- **R1-17-3 "an Agent's Silver record stays with its opener":** `silver_escalations` enforces it on
  the merge paths (verified). The watch still writes an `escalation.closed` for an Agent's record when
  the User closes the issue (finding 6, the test pins `agent == OPENER`).
- **R1-17-4 "a CLOSED issue writes `escalation.closed` for its opener as `issue closed on GitHub`, and
  the watch ends":** verified, and it drops the last reply (finding 3). Confidence high.
- **R1-17-5 "the PO skill says by package name alone, without a version":** verified in the skill diff.
- **Commit message "a planned package matches with its version":** verified by probe: `ruff==0.17.3`,
  `ruff>=0.17.3`, `ruff~=0.17`, `requests[security]==2.26.0`, `@scope/pkg[extra]>=1.0`,
  `left-pad@1.2.0`, `ruff 0.17.3` all compare as their bare names. Confidence high.
- **`_licence` nested match test:** verified; the loop also accepts any depth of nesting.

## Other

- **Corner: an ask refused after the close.** The fix asks before the close, so a refused ask leaves
  both records as they were (`test_should_keep_one_issue_when_the_silver_ask_is_refused_and_retried`,
  1 comment, 1 closed record). Handled.
- **Corner: a replay of the close.** Handled. `jsonl_record_repository.append`
  (`:75-78`) returns the first record for a repeated request id with the same content, so a replay
  writes no second close; the close paths also re-read state and skip a record no longer watched.
- **Corner: a legacy issue already closed.** `gh issue close` is called again on the closed issue by
  `_close_silver_escalations`; a fault there `continue`s and the watch backstop retries while a record
  is watched. Handled, but the reuse of that closed issue for a new ask is finding 1.
- **Corner: an Agent's Silver record.** The merge paths filter `opener == RUNNER`; the record and its
  issue stay open. Handled. The duplicate ask is finding 5; the close attribution is finding 6.
- **Corner: a User close while a reply lands.** Finding 3.
- **Corner: a plan package with `==`, `>=`, extras.** Handled; probe values above. `dependency_flags`
  silences all seven spellings against both manifest sides, and the dot stays distinct.
- **Corner: a re-grade at the same SHA.** Handled on the happy path: the record at that SHA is watched,
  `_reopen_silver` returns, and the grade answers done (3 records after the supersede-and-reopen test).
  The two residuals are finding 1 (closed issue) and finding 2 (close failure).
- **Corner: a superseded record with no issue.** A record whose `issue` is absent or non-numeric is
  dropped by `escalations_from` (`escalation.py` `try/except`), so `silver_escalations` never names it
  and nothing raises (probe: `[]`). There is no issue to close; safe.
- **Corner: a watch cursor.** A state read that fails keeps `moved[issue] = since or opened_at` and
  only raises when every read failed; a closed issue leaves the replaced cursor map; a cursor reset
  re-reads history and `_append_item` dedupes. Handled except finding 3.
- **The merge test now seeds two distinct issues** (84, 89), so it can fail the legacy shape; the
  watch test seeds (62 closed, 61 open). The round-1 demonstration gap is closed.
- **`_package_name` non-string plan entry** would raise `AttributeError`; pre-existing (the old code
  also raised on a non-string), and the plan schema types the list as strings.
