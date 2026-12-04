# Verification-gap review — Story 9.11 (round 3)

- Lens: Verification Gap Finder only.
- Object: `git diff 1848f05..7d641b1` on `feat/9-11-user-words`; context `git diff 6d9e69c..7d641b1`.
- Story: `epics.md:2461-2480`; record `spec-9-11-the-users-words-reach-the-agent.md`.
- Round-2 findings: `triage-9-11-r2.md`. Fixed rows are re-checked only where the asked test is still weak.

## Commands run

- `pytest -q` at `7d641b1` → **6140 passed in 385.34s**. Matches `report-build-9-11.md:188` and the spec.
- `node --test "installer/**/test_*.mjs"` → **36 tests, 36 pass, 0 fail**. Matches the record.
- Mutation runs below used a backup copy and `git checkout` restore. `git status` shows no runtime file changed by this review.
- The tree changed under the review: `deferred-work.md` and `current-situation-epic-9.md` show uncommitted edits from another session. Findings cite `git show 7d641b1:<path>`.

## Asked checks

| Check | Result |
| --- | --- |
| Three edit-guard tests fail when their guard is deleted | **PASS.** Deleting each guard alone: guard 1 fails only the reply edit test; guard 2 only the Plan edit test; guard 3 only the Silver edit test (`1 failed, 2 passed` each). |
| Ready-fail retry proves ready before the push | **FAIL.** Test passes when `_ensure_ready` is moved after `_approve`. See F1. |
| 13-flag cap test fails at 20,001 | **FAIL.** `CONTEXT_CHARS = 20_001` keeps the test green. See F2. |
| M1 dedupe test fails if the key changes | **PASS.** Keying `review_item` by `review.numeric_id` fails `test_should_write_no_second_item_when_the_old_node_id_key_already_names_the_review`. |
| Later-inline-comment test fails if the read is removed | **PASS.** Removing the second `for review in reviews:` loop fails `test_should_write_one_item_for_an_inline_comment_added_after_its_review` (`Right contains one more item: 'Rename this flag.'`). |
| `CF208` test asserts the exact new sentence | **PASS, but not in the hook test.** `test_check_tool_use_usecase.py:739` compares the reason to `ErrorCode.PANE_QUESTION_DENIED.message`, so it is tautological. `test_error_codes.py:30` pins every message to its `error-codes.md` row, and that row now names the Delivery Manager. The Story spec still carries the old sentence; see F3. |
| Record counts match 6140 | **PASS.** `6140 passed`; installer `36 pass`. |
| T12/T13 and the L1 items recorded with owners | **FAIL for T12.** T13 and the three L1 rows carry `owner:`. T12 is only a triage row with `Accepted`. See F4. |
| UAT `NOT RUN` consistent with the case | **PASS.** `TC-9.11-01` header is `NOT RUN`, the harness gate says control PARTIAL and names the missing live model turn, and no 9.11 run folder exists. |

## Findings

### F1 — The ready-fail test cannot fail when ready moves after the approve push

- **Severity**: high
- **Changed surface**: `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:642`
  `    approved = world.github.state.head_sha` and `:651` `    assert approved == world.head`.
  Correct code: `execute_request_usecase.py:737` `        self._ensure_ready(state, "Plan")`.
- **Gap**: `approved` and `world.head` are the same value captured from the same state, so the assertion
  is tautological. `FakeGitHub` moves `state.head_sha` only in `merge_pr` (`:165`), not on the real
  `_git.push` inside `_approve` (`execute_request_usecase.py:1955`). A ready call placed after `_approve`
  therefore pushes the `approved_by:` head and still leaves the fake at `world.head`, so the retry
  passes. The order claim in `report-build-9-11.md:170` and the spec triage row is not verified.
- **Mutation**: moved `self._ensure_ready(state, "Plan")` from before `_approve` to after it; the test
  stayed green (`1 passed`). Same result from `kinds.index("ready") < kinds.index("merge")`, because the
  moved call still precedes `merge`.
- **Consequence**: the P2 regression (a ready failure after the push leaves the PR stuck) ships
  undetected.
- **Smallest closing test**: after the failed first `execute`, assert the remote branch did not move:
  ```
  assert run_git("--git-dir", str(world.origin), "rev-parse", "plan/epic-3").strip() == world.head
  ```
  Checked: passes at `7d641b1`; fails with the ready call moved after `_approve` (branch head becomes
  `cb358877…` against `ba39406c…`). Alternative: make `FakeGitHub.read_pr` return the origin head so the
  second `_check_pr` sees the moved SHA.

### F2 — The 13-flag cap test imports the cap, so an off-by-one passes

- **Severity**: medium
- **Changed surface**: `runtime/celestia/shared/domain/rules/test_silver_review.py:137`
  `    assert len(context) <= CONTEXT_CHARS`; `silver_review.py:27` `CONTEXT_CHARS = 20_000`.
- **Gap**: the assertion uses the module constant, not the schema value
  (`designs/06-data-modeling/_common.schema.json:94` `"maxLength": 20000`). Setting
  `CONTEXT_CHARS = 20_001` makes `escalation_context` return a 20,001-character context while the test
  stays green, and the record write would refuse it.
- **Mutation**: raised `CONTEXT_CHARS` to `20_001`; `test_should_cap_the_whole_escalation_context…`
  passed (`1 passed`).
- **Consequence**: a one-character cap regression is invisible until a real Silver grade writes a record.
- **Smallest closing test**: assert the literal bound in the same test:
  `assert len(context) <= 20_000`, and `assert CONTEXT_CHARS == 20_000` to keep the constant checked.
  With the constant at 20,001 the first assertion fails.

### F3 — The Story spec still prints the old `CF208` sentence

- **Severity**: low
- **Site**: `spec-9-11-the-users-words-reach-the-agent.md:111`
  `- **Role path (T6).** `CF208` reads "the Plan PR for a split, or an Escalation your Role may open".`
- **Gap**: the shipped constant (`error_codes.py:75-77`), the design row (`error-codes.md:25`) and the
  sync test say "an Escalation the Delivery Manager raises". The implementation section of the Story
  record contradicts them, so a reader checking T6 or M6 against the record sees the reverted sentence.
- **Smallest closing check**: update the line to the shipped sentence. No new test is needed; the
  existing sync test already pins code to the design row.

### F4 — T12 is accepted without an owner

- **Severity**: low
- **Site**: `spec-9-11-the-users-words-reach-the-agent.md:197`
  `| T12 UAT NOT RUN | Accepted | the case names the missing court and real App comment |`
- **Gap**: T13 and all three L1 rows carry `owner:` in the `deferred:` block. T12 appears only in the
  triage log with `Accepted`, so the accepted live-court gap has no registered owner.
- **Smallest closing check**: add a `deferred:` row for T12 with an owner (for example the
  leader-scheduled court run), matching T13's row.

### F5 — `deferred-work.md` still defers the ready step that this range ships

- **Severity**: low
- **Site**: `deferred-work.md:534-535` at `7d641b1`
  `summary: A Plan PR opened as a draft (RD-6) cannot merge: `gh pr merge` refuses a draft, and the egress table has no `gh pr ready` row or command.`
- **Gap**: the entry was added by `a42baed` and says 9.12 must add `gh pr ready`. `1848f05` already has
  `_ensure_ready` calling `ready_pr`, and `8683f34` added the egress row. The register sends the next
  Story after a fixed item, which its own header forbids.
- **Note**: the working tree already removes this entry (uncommitted, another session). Confirm before
  fixing twice.
- **Smallest closing check**: `grep -c "gh pr ready" .ai-aftifacts/implementation-artifacts/deferred-work.md`
  on the committed head returns `0`.

## Not re-reported

P3, M1, M2 are fixed and their tests now fail on the stated mutation. P1's fault-retry test and M4's two
draft tests were not part of the asked checks; no regression seen in the full run.
