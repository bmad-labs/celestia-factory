# Review — Verification Gap Finder, Story 9.15, round 3

Fix diff `7edbe47f...c7da63bd` on `feat/epic-9-reliability`; read at `c7da63bd`. The range also holds
Story 9.18 (`5487a776`), so this review reads only the 9.15 commit (`git show c7da63bd`). Scope: the round
2 rows in `triage-9-15-r2.md` (R2-15-1 … R2-15-8).

## Verdict

PASS with findings. Six of the eight rows have a test that fails under its mutant. R2-15-3's named test is
a false pass: deleting the `_seen_open` settle leaves it green, and only a test filed under R2-15-6 reds.
The `_settled_pr` marker half added for R2-15-6 is unpinned.

## What was checked

- **Row → test → mutant:**

  | Row | Test | Fails under its mutant |
  | --- | --- | --- |
  | R2-15-1 | `test_should_keep_the_recorded_branch_when_the_worktree_moved_to_a_side_branch` | Yes. Reading `git.current_branch` again makes the alt push accepted and writes the move (spot-check M1 in `/tmp`). |
  | R2-15-2 | `…_when_a_parked_run_is_claimed_again_at_the_same_head`, `…_a_merging_run_…`, `…_a_send_back_push_repeats_the_head` | Yes. Reverting both keys to `:<lab_loop>:<review_cycle>` reds all three (M2). |
  | R2-15-3 | `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open` | **No.** Finding 1. The same deletion reds `test_should_not_announce_again_when_a_settled_pr_reopens` (filed under R2-15-6). |
  | R2-15-4 | `test_should_read_nothing_when_the_worktree_branch_is_another_storys` | Yes. Returning `branch` without `branch_is_ours` writes the move and result (M5). |
  | R2-15-5 | `test_should_ignore_a_live_dev_entry_that_names_no_story` | Yes. Removing the `_warn_unnamed_dev` call leaves 0 warning lines; the test wants 1 (M6). |
  | R2-15-6 | `test_should_settle_on_the_marker_when_a_restart_finds_the_pr_still_open`, `test_should_not_announce_again_when_a_settled_pr_reopens` | Yes for the no-`pr` path. The `_settled_pr` marker clause is unpinned — finding 2. |
  | R2-15-7 | `test_should_keep_the_recorded_branch_when_the_worktree_moved_to_a_side_branch` (log line) | Yes. Removing the `_warn_once` call fails the `is not the Story's branch` assertion (M6). |
  | R2-15-8 | spec/plan key text, `test_should_answer_one_move_and_one_result_when_the_store_replays_the_same_ids`, `test_should_keep_the_read_when_the_cost_reading_fails` | Yes for the cost test (removing `LookupError` from the except reds it, M7); the spec and plan now state the claim-id key and match the code. |

- **`_seen_open` settle:** `announce_setup_ready_usecase.py:167-169`. Deleting the block keeps
  `find_pr_calls == 2` and `calls == ["assign","comment"]` in the named test: the second tick calls
  `find_pr` at `:118` before `_settled_pr` at `:120`, and there is no third tick. Verified in
  `/tmp/cf-r3-vg-9-15`; only the reopen test failed (`3 != 2`).
- **`branch_is_ours` guard:** `read_build_result_usecase.py:311`. The guard's removal is red, so R2-15-4
  pins it.
- **Marker settle, restart and reopen:** `test_should_settle_on_the_marker_when_a_restart_finds_the_pr_still_open`
  pins `_pass`'s `self._settled.add(key)` at `:141` (a fresh instance sees the marker, then a gone PR
  costs no second `find_pr`). The reopen test pins `_settled_pr`'s `self._settled.add` at `:168`.
- **Claim-id key:** move `runner:building:<story>:<head>:<claim id>` (`:363-364`), result
  `runner:build:<story>:<head12>:<claim id>` (`:713`, `:730`). The parked, merging and send-back tests
  red when the key returns to the counters, so a re-claim at one head writes its own result and one DM
  item.
- **Docs/tests:** spec `:91`, `:102`, `:140-141` and plan `:121`, `:126` state the new key. The deleted
  partial-validation test leaves the accepted limit in the spec only (see Other findings).
- **Mutants** spot-checked in `/tmp/cf-r3-vg-9-15`, removed after (M1 R2-15-1, M2 R2-15-2, M3 the
  `_seen_open` deletion, M4 the `_settled_pr` marker clause, M5 the guard, M6 the two log calls, M7 the
  cost `LookupError`).
- **Gates:** a clean detached worktree at `c7da63bd` ran `7107 passed` (7:40). The three touched test
  files also pass on their own (124 passed).
- **UAT/journey:** `TC-9.15-01` is NOT RUN. Scenario 1 reads the runner `building` move, the result at the
  pushed head and the DM item; Scenario 2 reads the PR assignee and the one marker comment. It does not
  exercise the restart/reopen settle. No AC rests on it: both ACs have unit proofs.

## Findings

### 1. [medium] R2-15-3's named test passes with the settle deleted

- **Changed surface:** `announce_setup_ready_usecase.py:167-169`, the `if key in self._seen_open:` settle
  that marks a PR seen open and now gone as settled.
- **Impacted site:** `_settled_pr` at `:150-170`, reached from `:120` for a setup run whose `pr` field is
  None (the Validator's `validating` move names no PR, so this is the production shape).
- **Existing test evidence:** `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open`
  (`test_announce_setup_ready_usecase.py:299-310`) runs two loops. Tick 1 finds the PR, assigns and
  comments. Tick 2 calls `find_pr` at `:118` regardless, then `_settled_pr`. So
  `(find_pr_calls, calls) == (2, ["assign", "comment"])` in both worlds. Verified: deleting the
  `if key in self._seen_open:` block kept this test green; only
  `test_should_not_announce_again_when_a_settled_pr_reopens` failed (`find_pr_calls 3 != 2`).
- **Missing verification:** a third tick after the vanish, asserting `find_pr` is not called again (or an
  assertion that the second and third ticks add no `find_pr`).
- **Demonstration:** drop the settle. The named test still passes; the loop's polling stop is pinned only
  by the reopen test, which the builder files under R2-15-6, not R2-15-3.
- **Consequence:** the row's stated gate ("the mutant that deletes it must red") is not met by its own
  test. A reader takes the test as the settle's proof and it proves nothing. No regression ships, because
  the reopen test catches the deletion.
- **Disposition:** `patch`. Add a third `target.execute_loop()` after `github.pull = None` and assert
  `find_pr_calls == 2`, or assert the second and third ticks add no `find_pr`.

### 2. [low] The `_settled_pr` marker half is unpinned

- **Changed surface:** `announce_setup_ready_usecase.py:162-164`, the `or self._github.find_comment(run.pr,
  marker, review_thread=False)` clause added so a named PR whose merge `read_pr` cannot report still
  settles on its marker.
- **Impacted site:** a run with `run.pr` set, `find_pr` answering None, and `read_pr` answering OPEN.
- **Existing test evidence:** `test_should_stop_polling_when_the_setup_pr_is_merged_or_closed`
  (`:285-296`) seeds `pr=PULL` but `state=MERGED/CLOSED`, so the `or` short-circuits before
  `find_comment`. The restart and reopen tests use the default `_validated_run()` (`:159-160`), which
  names no `pr`, so they take the `_seen_open` half. Verified: removing the `or find_comment(...)` clause
  left all 18 announce tests green.
- **Missing verification:** a run with `pr=PULL`, `github.pull = None`, `github.state = "OPEN"`, and the
  marker posted; a second tick must not call `find_pr` again.
- **Demonstration:** remove the clause. `_settled_pr` returns False unless `_seen_open` holds the key, so
  the loop re-polls every tick for a PR it announced already.
- **Consequence:** the run.`pr` half of R2-15-6 ships unpinned. Exposure is narrow: `find_pr` lists open
  PRs by head branch (`github_gh_api.py:100-104`), so an OPEN `read_pr` with no list hit needs a renamed
  head or a GitHub inconsistency. This is the same shape and size as round 2's `branch_is_ours` finding,
  which was rated low.
- **Disposition:** `patch`. Add the test above and assert `(github.find_pr_calls, github.calls) == (1,
  [])` after two ticks.

## Other findings

- `report-builder-9-15-fix2.md:16` and the spec's round-2 note say the partial-validation limit stays in
  "the rule docstring". `validation_passed.py:1-10` does not state it; only the spec records it
  (`spec-9-15-…:194`). The claim is inaccurate, not the code.
- `designs/01-project-structure/modules.md:182` still describes `AnnounceSetupReadyUseCase` as "whose
  every result at its PR head passed" and omits `idle`, open, non-draft and `main`. Triage R2-15-8 listed
  it. The builder deferred it as a correct-course edit because the design package is outside the G1–G4
  boundary (AGENTS Policy). The doc stays stale until that edit lands.
