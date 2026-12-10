# Review — Verification Gap Finder, Story 9.15, round 2

Fix diff `0c336f02...7edbe47f` on `feat/epic-9-reliability`; read at `7edbe47f`. Scope: the round 1 rows
(`triage-9-15-r1.md`, `review-verification-gap-r1-s9-15.md`).

## Verdict

PASS with findings. One medium false pass and one low false pass; one other finding. Every R1 row has at
least one test that fails under its mutant. Two sub-behaviours of a row's fix have no failing test.

## What was checked

- **R1 row → test that can fail:**

  | Row | Test | Fails under mutant |
  | --- | --- | --- |
  | R1-15-1a | `test_should_announce_when_the_dm_moved_the_run_after_the_validation_passed[3]`, `test_should_pass_when_the_dm_moved_the_run_after_the_validation_passed` | Yes. Restoring `run.state is not VALIDATING` in `validation_passed.py:30` makes the three announce cases red (builder mutant 1; logic re-read: the fixture's last move really sets `parked`/`reviewing`/`claimed`). |
  | R1-15-1b | `test_should_write_a_new_result_when_a_send_back_push_repeats_the_head`, `…_building_move_keyed_on_the_head…` | Yes. Verified in `/tmp` (mutant M1): dropping `review_cycle` from `_write_building`'s id reds 3 tests. The result key is pinned too: `FakeRecords.append` raises `CF104` on a repeated id with different content (`fakes.py:52-68`), so a `:0` key reds the two-result assertion. |
  | R1-15-2 | `test_should_skip_a_push_of_another_branch_when_the_claimed_head_is_read`, `…_read_the_recorded_setup_branch…` | Yes for the push-branch compare and the recorded setup branch. The parent guard `branch_is_ours` is not pinned — finding 2. |
  | R1-15-3 | `test_should_ignore_a_live_dev_entry_that_names_no_story` | Yes. `live_dev_session` would make the entry live, reach `has_result`, and emit `StopSessionCommand`; the test asserts `bus.commands == []`. |
  | R1-15-4a | `…_the_setup_pr_is_a_draft`, `…_targets_another_base`, `…_head_moved_after_the_validated_sha` | Yes. Each drops one conjunct of `announce_setup_ready_usecase.py:122`. |
  | R1-15-4b | `test_should_stop_polling_when_the_setup_pr_is_merged` | Only for the `run.pr` path. The `_seen_open` path (the production one) is not pinned — finding 1. |
  | R1-15-5 | `test_should_read_no_push_log_when_the_hook_reads_a_building_run` (0 reads), `…_once_when_the_hook_reads_a_claimed_run` (1) | Yes. Dropping the `RunState.CLAIMED` term in `execute` reds the first (`reads 1`, not `0`). |
  | R1-15-6 | `test_should_take_a_cost_reading_after_the_building_move` | Yes. A missing command leaves the unpack `[cost] = …` empty. |
  | R1-15-7 | `test_should_assign_the_user_and_comment_once…` (`looked_up == {BRANCH}`), `…_newest_push_names_another_sha` (`looked_up == []`) | Yes. `find_pr(run.story_id)` or a hard-coded branch reds the first; dropping the sha match in `_push_at` reds the second. |
  | R1-15-8 | `…_dm_moved_the_run…` (parked passes), `…_never_recorded_a_validated_sha` | Yes. The asked-for state guard is gone; the new rule is pinned from both sides. |
  | R1-15-9 | first announce test asserts `Ready for you to merge into main.` (`test_announce_setup_ready_usecase.py:205`) | Yes. |
  | R1-15-10 | partial-validation, controller, assign-failure, key idempotency, git-HEAD-ahead (`…_worktree_head_is_ahead…`), `_head` reuse (`…_read_no_git_head_when_a_parked_run…`), docstrings | Yes; the poll stop is finding 1. |

- **Announce-after-move test:** `test_should_announce_when_the_dm_moved_the_run_after_the_validation_passed`
  asserts `assigned == [(80, tannt)]` and one body after a real last move to `parked`/`reviewing`/`claimed`.
  The rule's own twin (`test_validation_passed.py:74-82`) asserts `True` from `RunState.PARKED`. Both halves
  can fail.
- **Counter-keyed move:** id `runner:building:<story>:<head>:<lab_loop>:<review_cycle>`
  (`read_build_result_usecase.py:307`); `Run.move` keeps both counters (`run.py:118-125`) and the move's
  fields carry them (`:296-304`), so the next read rebuilds the same key. Pinned by the `:0:1` assertion and
  by `…_store_refuses_a_repeated_move_id`.
- **Own-branch / own-Story Dev / PR state / push-read scope / cost / `find_pr` / state guard / body:** each
  read against its test above.
- **Mutants re-run** in an exported copy at `/tmp/cf-r2-vg-9-15`, removed after:
  1. drop `{moved.review_cycle}` from the building-move id → 3 failed (the key test, the send-back test, the
     cost test). Expected.
  2. delete the `elif key in self._seen_open:` settle in `_settled_pr` → all 14 announce tests pass. This is
     finding 1's evidence.
  3. (extra) `_own_branch` returns `branch` with the `branch_is_ours` guard removed → all 93
     `test_read_build_result_usecase` tests pass. This is finding 2's evidence.
- **UAT/journey:** `TC-9.15-01` covers the live behaviour: Scenario 1 reads the runner `building` move, the
  result at the pushed head and the DM item from the records; Scenario 2 reads the PR's assignee and the one
  marker comment from GitHub. It is NOT RUN. No AC is proven only by it: both have unit proofs.

## Findings

### 1. [medium] The `_seen_open` settle has no test, and it is the path production takes after the merge

- **Changed surface:** `announce_setup_ready_usecase.py:155-157`, the `elif key in self._seen_open:` branch
  that settles a PR seen open and now gone, plus `self._seen_open.add(key)` at `:133`.
- **Impacted site:** the loop for a setup Story whose run carries no `pr` — `_settled_pr` at `:143-158`
  called from `:117`. The Validator's `run set` names `story_id`, `to: validating`, `lab_id` and `sha` only
  (`skills/factory-validator/SKILL.md:59-61`); `_fields` writes `pr` only when the request names it
  (`set_run_state_usecase.py:449-450`). A first-pass setup run therefore has `run.pr is None`.
- **Existing test evidence:** `test_should_stop_polling_when_the_setup_pr_is_merged`
  (`test_announce_setup_ready_usecase.py:285-295`) seeds `_move("validating", SHA, pr=PULL)` — the `run.pr`
  branch, not the `_seen_open` one — and no other test reaches `_seen_open`. Verified in `/tmp`: deleting the
  `elif` keeps all 14 announce tests green.
- **Missing verification:** a first loop that sees the PR open (it announces, or finds the marker) followed
  by a loop where `find_pr` answers `None` with `run.pr` still `None`; `find_pr` must be called a finite
  number of times.
- **Demonstration:** drop the `elif`, or stop adding to `_seen_open`. The suite stays green and, after the
  User merges, every tick calls `find_pr` (one `gh pr list`) and logs "no open PR names …" forever — the
  exact defect R1-15-4 was raised to fix.
- **Consequence:** the half of R1-15-4 that matches the real record shape ships unpinned; the loop's
  polling stop can regress to infinite polling with no test failing.
- **Disposition:** `patch`. Add `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open`: run
  one loop with `FakeSetupGitHub()` (no `pr` on the run), then set `github.pull = None`, run a second, and
  assert `find_pr_calls == 2` and no second write. Same fake and shape as the merged test.

### 2. [low] `_own_branch`'s `branch_is_ours` guard is unpinned

- **Changed surface:** `read_build_result_usecase.py:274-279`, `return branch if branch_is_ours(run.story_id,
  branch, setup) else None`. R1-15-2's fix is "the claimed head takes the newest push of the Story's **own**
  branch".
- **Impacted site:** `_claimed_head` at `:245-247`, reached by every `claimed` read.
- **Existing test evidence:** the R1-15-2 test (`test_read_build_result_usecase.py:1490-1501`) keeps the
  worktree on the Story's own branch (`BRANCH`) and puts the **push** on another branch, so it pins the
  `record.fields["branch"] != own` compare at `:258`, not the `branch_is_ours` guard. The setup twin
  (`:1504-1549`) also has worktree branch == recorded branch. `test_should_write_no_result_when_the_worktree_is_on_another_story_branch`
  (`:700-710`) is a `building` run, so it never calls `_own_branch`. Verified in `/tmp`: returning `branch`
  unconditionally keeps all 93 read tests green.
- **Missing verification:** a `claimed` read whose worktree is on another Story's branch, with a
  `branch.pushed` that names this Story at that branch, reads nothing.
- **Demonstration:** drop the guard; the read accepts the foreign worktree branch and writes a `building`
  move and a result at a head this Story's PR cannot carry — R1-15-2's shape in the other direction.
- **Consequence:** the "own branch" clause of the row rests on one unpinned line. The record's `story_id`
  and the push-side `own_branch` guard make the wrong input hard to produce, so the exposure is small.
- **Disposition:** `patch`. Extend the existing R1-15-2 test, or add one, with `git=_read_git(branch="story/4-6-build")`
  and a push of `STORY` on `story/4-6-build`; assert no move and no result.

## Other findings

- The r1 triage offers `story_id == story, **or its worktree is the Story's**` for the claimed read's live
  Dev (`triage-9-15-r1.md` R1-15-3), but `live_story_dev` requires `session.story_id == story_id` only
  (`shared/domain/rules/live_session.py:90-93`), and `test_should_ignore_a_live_dev_entry_that_names_no_story`
  pins the opposite. A registry entry with no `story_id` that holds this Story's worktree is therefore not
  the read's Dev: `_pass` returns at `read_build_result_usecase.py:219-221`, the Stop hook refuses the same
  entry (`:164-166`), and `ReconcileRunsUseCase` does not re-dispatch while `live_dev_session` calls it live
  (`reconcile_runs_usecase.py:100-106`). The run waits for that session to end rather than a tick. No test
  fails either way, because no test seeds a no-`story_id` entry whose worktree is the Story's.
