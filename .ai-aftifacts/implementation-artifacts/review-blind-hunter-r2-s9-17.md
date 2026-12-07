# Blind Hunter — Story 9.17, round 2

Diff `13325e9e..af45f4e0` on `feat/epic-9-reliability` (75 files, 2286/269), read at `af45f4e0`. The
Story 9.17 fix is `af45f4e0` alone (22 files, 661/114); the other three commits in the range are 9.15 and
9.18 and are not judged here.
Fix-diff floor: 67 023 bytes = 67.0 kB; sqrt(67.0) = 8.19; floor(8.19 + 1) = **9 → N = 9**.
Probes ran on a `/tmp` copy of `runtime/` + `installer/presets` (mutants and one scenario test), then the
copy was removed. No repo edits; HEAD restored to the branch.

Scope: the r1 rows only. An old finding is repeated only where the fix is incomplete.

## Verdict

FAIL. One high, two medium, four low. The high one is new: the R1-17-4 fix reads the issue state
**before** the comments, so a User who answers and closes the issue loses the answer — the exact defect
AC 1 exists to stop. The medium pair: a new-SHA Silver grade after the User closed the issue asks into
the closed issue, and the reopen test does not pin its own ask.

## Findings

### 1. **[high] An answer posted on an issue the User then closes is never heard**

- `watch_github_usecase.py:165` reads the state first, and `:183` leaves the loop before the comment
  read:
  ```python
  state = self._github.issue_state(escalation.issue)
  ...
  if state.upper() == "CLOSED":
      self._records.append(ESCALATION_LOG, closed_record(escalation, escalation.opener,
                                                         "issue closed on GitHub", ...))
      continue
  ```
- **Trigger:** the User comments the answer and closes the issue before the next 60 s loop pass (or a
  maintainer closes it after the answer). The comment is never in the inbox, the record closes as
  `issue closed on GitHub`, and the cursor for the issue is dropped.
- **Probe (fresh comment at 08:35, cursor 08:30:01, state `CLOSED`):** `escalation.closed` written,
  `records.records(inbox_log(OPENER))` `[]`. The same input with state `OPEN` writes one `inbox.item`.
- **Why the test misses it:** `test_should_stop_watching_when_the_user_closes_the_issue`
  (`test_watch_github_usecase.py:357-372`) seeds `_comment()` at `ANSWER` 08:30:00 with
  `ANSWERED_CURSOR` 08:30:01, so the only comment is deliberately stale; the fresh-comment case cannot
  fail.
- **Consequence:** AC 1's Then ("the runner writes a `user-reply` item for that comment") is false for
  this order, and R18's "answer into a void" returns through the fix for it.
- **Disposition:** `patch`. Read the comments and write the items first, then read the state and close;
  or, on `CLOSED`, read the comments before closing and never drop an unread item. Add a fresh-comment
  variant of the existing test, red before the reorder.

### 2. **[medium] A new-SHA Silver grade after the User closed the issue asks into the closed issue**

- `execute_request_usecase.py:628`:
  ```python
  latest = earlier[-1] if earlier else (mine[-1] if mine else None)
  ```
  With every runner Silver record of the PR closed (the user-closed issue at :171 is the only path that
  produces this on an open PR), `earlier` is empty and `latest` is a **closed** record, so the ask
  comments on its closed issue and opens none.
- **Probe (`/tmp` copy):** seed the first Silver record at issue 77, append its close
  `issue closed on GitHub`, grade the next head — `opened_issues [77, 77]`, `issues_after 1` (no new
  issue), and one new comment on 77. The next watch tick reads state `CLOSED` and closes the new record,
  so the question never reaches the User; each retry repeats it.
- **Consequence:** AC 2 says the new context goes on "the PR's open Silver Escalation". No Silver
  Escalation is open here, so the comment is posted where the User looks only if they still watch a
  closed issue.
- **Not needed for R1-17-1:** on a refused ask the earlier record stays open, so `earlier` is non-empty
  on the retry. The `mine[-1]` fallback buys nothing and is the trigger.
- **Disposition:** `patch`. Fall back only to a record whose issue is known open, else `issue=None`;
  one test that grades after a user close and asserts a new issue.

### 3. **[medium] The reopen test does not pin its own ask**

- `test_execute_request_usecase.py:4453-4475` asserts `len(opened) == 3`,
  `len(_events(world.github, "issue")) == issues_before`, the newest record's `(issue, sha)`, and the two
  close outcomes. It never asserts the question reached issue 77.
- **Mutant (`/tmp` copy):** replace `comment_once(...)` in `_comment_issue`
  (`open_escalation_usecase.py:109-118`) with a no-op. This test stays green
  (`2 failed, 1 passed`; the red ones are the new-SHA comment test and the refused-retry test). A refactor
  of `_reopen_silver` that appends the record through the records repository instead of
  `OpenEscalationCommand` — no comment at all — also passes it.
- **Consequence:** `report-builder-9-17-fix1.md` R1-17-6 claims the reopen "asks again on the same
  issue"; only "no new issue" is tested. AC 2's user-visible half is unpinned on the reopen path.
- **Disposition:** `patch`. Assert `[n for n, _, _ in world.github.posted if n == 77]` gained one entry
  with `first[:12]` in it.

### 4. **[low] The spec's AC 2 map names a test that no longer exists**

- `spec-9-17-…:181` still lists
  `test_should_close_every_silver_escalation_of_the_pr_when_it_merges`; the fix renamed it to
  `test_should_close_every_silver_issue_of_the_pr_when_it_merges`
  (`test_execute_request_usecase.py:4390`). `plan-9-17.md:270,511` and `report-builder-9-17.md:16` carry
  the old name too. Same class as R1-17-7; the replacement test exists and passes.

### 5. **[low] `open_silver_escalations` is production-dead and its docstring is now wrong**

- `escalation.py:129-131` has no production caller after the fix (`git grep` shows only the rules module
  and its test); the two close paths and `_escalate_silver` use `silver_escalations`. Its docstring,
  `"""The silver-review Escalations of this PR that no close record ended, oldest first."""`, omits the
  new `opener == RUNNER` restriction its delegate enforces. Delete it, or state the opener rule.

### 6. **[low] The watch's own docstring still describes only the comment read**

- `watch_github_usecase.py:152` says "Every watched Escalation's new User comments; the count of issues
  actually read". The method now also makes one `issue_state` call per watched Escalation and writes a
  close record on `CLOSED`. The one paragraph a reader checks for the loop's order hides the order.

### 7. **[low] The proposal reads `Applied` while its approval is still unrecorded**

- `sprint-change-proposal-2026-12-07-9-17-board-escalation-docs.md:5` now reads `Status: **Applied.**`,
  and `:277` still reads `| 6. Final review | Open — the build leader records approval ... |`. The
  `## Verification` of the spec calls C1–C3 "approved". r1 finding 7's second half: the fix changed the
  word, not the evidence, and `AGENTS.md` Policy asks for the User's approval before a design edit.

## Checked and sound

- **Version normalise** (`_package_name`): probe output — `ruff==0.17.3`→`ruff`, `ruff 0.17.3`→`ruff`,
  `ruff[dev]==0.17.3`→`ruff`, `ruff~=0.17.3`→`ruff`, `@types/node@^20.1.0`→`@types/node`,
  `left-pad@^1.2.0`→`left-pad`, `zope.interface` and `github.com/x/y` unchanged. `dependency_flags`
  silences both manifests for each planned spelling and still flags the other package. Manifest-side names
  come from `_REQUIREMENT` (name only), so the strip cannot eat a marker.
- **Opener filter**: `silver_escalations` filters `opener == RUNNER`; both close paths use it; the watch
  backstop's PR set filters too. An Agent's Silver record is untouched at the rule, the merge and the
  watch levels (tests at `test_escalation.py:419`, `test_execute_request_usecase.py:4408`).
- **Legacy close**: distinct issues 84/89 both close on merge and on the watch backstop; dedupe by issue
  keeps one `close_issue` per number; only a watched record gets a close row.
- **Ask-then-supersede**: on a refused ask no close row is written (test at `:4433`); the retry keeps one
  issue and one comment key; the same-SHA open record returns early.
- **The five contracts**: `risk_flags` `(flag, path, subject)` key (`test_risk_flags.py:481`), the Silver
  kind filter with a `rescue` on the same PR (`test_escalation.py:393`), `from_params` ignoring `issue`
  (`test_open_escalation_usecase.py:193`), and the two named tests (`:157`, `:174`) all exist. The
  rules/help/observing files: 181 passed in the copy (one unrelated schema-path failure from the copy's
  missing `.ai-aftifacts` tree). The Silver selection of the delivery file: 34 passed.
- **Board rows**: `_board_merged` returns at `0`; `_board_status` clears `board:sync` at `0` and the test
  now seeds a problem, so it can fail.

## Claim check

- `report-builder-9-17-fix1.md`, R1-17-1 "a refused ask retries on one issue": holds (test).
- R1-17-2 "close each distinct issue, a superseded record included": holds (two tests).
- R1-17-3 "no Agent's Silver record is superseded or closed": holds at both levels.
- R1-17-4 "a CLOSED issue writes `escalation.closed` for its opener ... and the watch ends": holds, but
  the answer on the same issue is lost (finding 1).
- R1-17-5 "`_package_name` drops a pip extra, a version specifier and an npm `@version`": holds (probe).
- R1-17-6 "it asks again on the same issue": the record is repinned, the ask is not (finding 3).
- R1-17-7 "the two named tests exist": holds; the spec map is stale (finding 4).
- R1-17-8 "the recommendation ... the PO skill ... the proposal reads Applied": holds as text; the
  approval evidence is still absent (finding 7).
- Four gates: not re-run in full. The reports carry 7121/37.
