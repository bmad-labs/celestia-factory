# Review — Edge Cases Hunter, Story 9.15, round 3

Fix diff `7edbe47f...c7da63bd` on `feat/epic-9-reliability`, read at `c7da63bd`. The 9.15 rows are
`c7da63bd` alone (`c7da63bd` touches 9 files; `5487a776` is Story 9.18 and is out of scope). Lens: list
the reachable paths that lack handling. No repo edits. Probes ran in an exported copy
`/tmp/cf-probe-9-15-r3`, removed; one mutation ran there too, restored before removal.

Scope: only the round-2 rows (`R2-15-1` … `R2-15-8`). Base `7edbe47f`.

Context read: `triage-9-15-r2.md`, `review-edge-cases-r2-s9-15.md`, `report-builder-9-15-fix2.md`,
`spec-9-15:84-140,169-200`, `plan-9-15.md:112-136`, `epics.md:2549-2564`, AD-6 / AD-8 / AD-11 / AD-23.

## Verdict

FAIL. Three medium, one low. The r2 rows are mostly closed: the recorded branch, the claim-id keys, the
marker settle, the side-branch line and the no-Story line all hold. Two medium defects remain on the code
the fix changed. First, `_own_branch` now depends only on the `worktrees.json` entry, and an absent entry
stalls a claimed run with no line and no record. Second, the claimed head comes from the recorded branch,
but the PR proof still comes from the live checkout, so the false `blocked` of r2 M2 returns when the
worktree sits on a side branch and the Dev pushed the Story branch.

## What was checked

- Every hunk of `c7da63bd`; the call sites of `_own_branch`, `_claimed_head`, `_claim`, `_write_building`,
  `_write`, `_warn_unnamed_dev`, `_warn_once`, `_pr_at_head`, `_setup_worktree`, `_settled_pr`,
  `_pass` (announce), `live_dev_session`, `live_story_dev`, `recorded_worktree_branch`.
- The three changed test modules at `c7da63bd`: `124 passed`.
- **Probe A** (`/tmp`, removed): a claimed run, a live `lab-1-dev`, a push of `story/4-5-build` at
  `2fde47a1…`, and `worktrees.json` with no entry for the worktree. Result: no building move, no result,
  no ring, and **no log line**. The same with `snapshots=None`.
- **Probe B** (`/tmp`, removed): a claimed run, the worktree on `story/4-5-alt`, `worktrees.json` recording
  `story/4-5-build`, and a push of `story/4-5-build` at `2fde47a1…`. Tick 1 writes
  `runner:building:4-5:2fde47a1b2c3…:<claim uuid>`; tick 2 (17 min later) writes
  `blocked`, reason `no PR at 2fde47a1b2c3`. `FakeBuildGitHub.looked_up == []`: the read never asked for
  `story/4-5-build`, because `_pr_at_head` compared `origin/story/4-5-alt`.
- **Probe C** (`/tmp`, removed): a claimed run and a live `lab-1-dev` whose entry names Story `4-6`. Two
  ticks: no move, no result, **no log line**.
- **Probe D** (`/tmp`, removed): the `_seen_open` settle deleted from `_settled_pr`, then the announce
  suite. `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open` **passed**;
  `test_should_not_announce_again_when_a_settled_pr_reopens` failed (`find_pr_calls` 3 vs 2).
- Corner results are in "Other".

## Findings

### 1. [medium] An absent `worktrees.json` entry stalls a claimed run with no line

- **Changed surface:** `read_build_result_usecase.py:297-310` `_own_branch` reads
  `recorded_worktree_branch(document, worktree)` (`:303`) and returns `None` when the entry is absent
  (`:305-306`). `setup_worktree.py:74-90` matches the entry by `path` only and never reads its
  `story_id`. Before this round the fallback was `self._git.current_branch(worktree)`, which always
  answered.
- **Trigger:** the file is absent, the entry was dropped by `RefreshWorktreesUseCase` (a folder without
  `.git`, or a closed Lab, `refresh_worktrees_usecase.py:104-118`), or an entry names another Story. The
  Dev is live and has pushed the Story branch.
- **Consequence (probe A):** `_claimed_head` answers `None` (`:266-267`), `_pass` calls `_forget_story`
  and returns (`:222-224`). No building move, no result, no DM ring, no line. The dispatch guard still sees
  the Dev as live, so the reconcile does not re-dispatch either. AC1's fact is never recorded and nothing
  names the stall; the spec's "Recorded limits" list does not name it.
- **Disposition:** `patch`. Log one line per `(Story, worktree)` when the record holds no branch, the same
  way R2-15-7 logs the skipped push. Keep the record as the only source of the branch: do not fall back to
  the live checkout, or R2-15-1 returns. Check the entry's `story_id` beside its `path`.

### 2. [medium] The claimed head comes from the recorded branch, the PR proof from the live checkout

- **Changed surface:** `read_build_result_usecase.py:550-573` `_pr_at_head` takes
  `self._git.current_branch(worktree)` (`:558`), then `branch_is_ours` (`:568`) or the recorded setup
  branch (`:559-567`); `_setup_worktree` (`:632-642`) also reads the live branch. The changed
  `_own_branch` (`:297-310`) reads the recorded branch. The two disagree.
- **Trigger:** the Dev leaves the worktree on `story/<id>-alt` and pushes the recorded `story/<id>-build`
  (the shape probe B uses; a `git push origin story/4-5-build` from the side checkout, or `--all`). A
  setup Story on a side branch hits the same split through `_setup_worktree`: `_committed_specs` finds no
  spec, so `build_outcome` answers `blocked`, `has no spec at HEAD`.
- **Consequence (probe B):** the move is written at the recorded head, then the proof fetches
  `origin/<live>` instead of `origin/<recorded>` and never asks `find_pr` for the Story branch. After
  `build_pr_wait_min` the read writes a false `blocked; no PR at 2fde47a1b2c3` while
  `origin/story/4-5-build` is that head and its PR is open. This is r2 M2's false result through the
  proof step, not the head step.
- **Disposition:** `patch`. Carry the branch `_claimed_head` used into `_read` → `_await_pr` →
  `_pr_at_head` and prove with it; keep the live checkout only for the `building` path, where `_head` comes
  from the checkout. Decide `_setup_worktree` from the recorded `kind`.

### 3. [low] A live Dev that names another Story is skipped with no line

- **Changed surface:** `read_build_result_usecase.py:313-331` `_warn_unnamed_dev` returns when
  `entry.story_id is not None` (`:322`). `live_dev_session` accepts only `None` or this Story
  (`live_session.py:53-75`).
- **Trigger:** the DM claims Story 4-5 in a Lab whose Dev entry still names Story 4-6. `live_story_dev`
  is `None`, `_warn_unnamed_dev` finds the entry and returns, and `_pass` forgets the Story.
- **Consequence (probe C):** the claimed run waits for that session to end with no record and no line.
  R2-15-5 asked for a line only for the `story_id=None` entry, so this is the remaining silent half; the
  reconcile cannot re-dispatch either.
- **Disposition:** `patch` (cheap). Warn once for any live Dev of the Lab whose entry is not this
  Story's, and name the Story it holds.

### 4. [medium] The test named for R2-15-3 does not pin the settle

- **Changed surface:** `test_announce_setup_ready_usecase.py:299-311`
  `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open`: tick 1 announces, tick 2 finds
  the PR gone; assert `find_pr_calls == 2`. The settle is the deleted block at
  `announce_setup_ready_usecase.py:167-169`.
- **Trigger (probe D):** delete the `_seen_open` block and run the suite. This test still passes, because
  the second tick is also the last tick: with or without the settle the count is 2.
- **Consequence:** the row's own evidence is a false pass. A reader of `report-builder-9-15-fix2.md:12`
  believes this test pins the settle; it does not. The behaviour is pinned by
  `test_should_not_announce_again_when_a_settled_pr_reopens` (`:328-345`), which failed under the mutant
  (`find_pr_calls` 3 vs 2), so the product path is right and only the named proof is wrong.
- **Disposition:** `patch` (test only). Add a third tick and assert `find_pr_calls == 2`, or assert the
  absence of the `no open PR names` info line on tick 3.

## Claim check

- **`report-builder-9-15-fix2.md:10`** — "`_own_branch` reads the branch `worktrees.json` recorded at
  dispatch, never the live checkout." Holds for the head; falsified for the proof: `_pr_at_head` still reads
  `current_branch` (finding 2, probe B). Confidence high.
- **`read_build_result_usecase.py:327-328`** — "One warning per fact: a stalled run is explained without
  one line per tick." Falsified: a missing record (finding 1) and a cross-Story Dev (finding 3) both stall
  with no line. Confidence high.
- **`report-builder-9-15-fix2.md:12`** — "`test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open`
  … the `_seen_open` settle stops the poll." Falsified by probe D. Confidence high.
- The other claims hold: the claim-id keys (tests at `:1637-1680`), the marker settle
  (`:313-326`), `CLOSED` beside `MERGED` (`:285-297`), the side-branch line (`:1690-1700`), the no-Story
  line counted once over two ticks (`:1633-1660`), and the docs now state the claim-id key
  (`spec:91-95,102-104,139-142`, `plan:118-131`).

## Other

Corner list, in the order given:

- **A worktrees record for another Story** — refused by `branch_is_ours` (test `:1757-1770`). When the
  entry's `path` differs, `_own_branch` answers `None` with no line: finding 1.
- **A missing record** — finding 1 (probe A; the `snapshots=None` shape behaves the same).
- **A `parked → claimed` no-op** — held. `_claim` takes the newest claim (`:244-255`); its `id` keys the
  move and result, and the test `:1711-1745` shows two results and one DM item.
- **A `merging → claimed` no-op** — held, same test shape at `:1748-1785`.
- **A replay of the claim** — held. The store answers a repeated request id whose content matches with the
  first record (`jsonl_record_repository.py:75-82`), so `claim.id` is unchanged and the second pass writes
  nothing (`test_should_answer_one_move_and_one_result_when_the_store_replays_the_same_ids`, 6 appends,
  1 move, 1 result).
- **A restart with the comment marker** — held: `_pass` adds the key to `_settled` on the marker
  (`announce_setup_ready_usecase.py:140-145`), and the test at `:313-326` shows one `find_pr` and no assign.
- **A reopened PR** — held: `_settled` wins at `:114-115` and the test at `:328-345` shows one comment over
  three ticks. Narrow accepted case: a settle that came from `_seen_open` after a failed `assign`, then a
  *new* PR number for the same SHA, is never announced. No AC path.
- **A closed PR with no marker** — accepted limit; the class docstring names it and `_settled_pr` needs the
  number (`:150-169`). One lookup per tick until a record names the PR.
- **A side-branch push** — held: one warning per `(story, sha, branch)` (`:283-294`) and the R2-15-1 test
  asserts the line.
- **A no-Story Dev** — held: one warning per `(Story, agent)` (`:313-330`), counted once over two ticks.
  The cross-Story half is finding 3.

Not verified here: the four gates, the other mutants, `TC-9.15-01` (NOT RUN, leader's). The `modules.md`
row is still the correct-course item the builder recorded.
