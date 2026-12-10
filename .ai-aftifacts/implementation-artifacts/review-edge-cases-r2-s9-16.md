# Review — Edge Cases Hunter, Story 9.16, round 2

Diff `01d4dc64...13f41314` on `feat/epic-9-reliability`, read at `13f41314`. Lens: list the
reachable paths the changed lines leave unhandled. No edits. Three probes ran in `/tmp` and were
removed.

Context read: `review-edge-cases-r1-s9-16.md`, `review-blind-hunter-r1-s9-16.md`,
`review-verification-gap-r1-s9-16.md`, `triage-9-16-r1.md`, `report-builder-9-16-fix1.md`,
`spec-9-16`, `epics.md:2571-2596`, AD-7, AD-23, `designs/README.md:180`, and the code at the diff
head: the four changed modules, `refresh_worktrees_usecase.py`, `delivery_module.py`'s timer order.

## Verdict

PASS on the r1 rows' main paths. No high. One medium, two lows. R1-16-2 and R1-16-9 hold when the
worktree still exists (a reuse): the record and the branch survive. They fail for a branch that is
recorded while its worktree is absent or was trashed by `_trash`: the cleanup removes the worktree
and keeps the record, and the runner's `delivery.worktrees` refresh, which runs before
`delivery.reconcile`, drops that record before the retry. The new test passes only because it
dispatches again without a refresh.

## What was checked

Corners asked for, with the result not in the findings below:

- **Same tip as main, different PR:** handled. `_branch_content_merged` answers False when
  `base == tip`; `_merged_pr` requires `state.head_branch == branch`, so another Story's PR that
  brought the tip into main does not close this Story.
- **Force-pushed setup branch:** handled. The gate re-fetches `origin/<branch>`; a squash merge is
  proved by content, a normal one by the PR whose head branch still names the branch.
- **Two setup Stories in one sync:** handled by the loop. Both `_done_on` commits are checked
  against their own status lines; the two run records share the staging SHA and have distinct keys.
  No test with two Stories.
- **Push already done:** handled. `_merge_and_push` pushes only when HEAD moved; `_write_merged_states`
  runs on the staging tip. A retry after a lost append re-detects by content or PR.
- **Branch owned by another Story:** refused `CF610` before any git step; a merge request from it
  answers `CF101`.
- **Repeated launch failure:** a new branch is deleted on every failure; a reused worktree keeps its
  record; the two other cases are findings 1 and 2.
- **Missing Story spec with a unit spec:** fixed. The unit spec copies first; the two-spec ambiguity
  still refuses later in `_launch`'s `_spec_path`, which is the plan read's job.
- **Append fault on the second of two:** handled by the per-Story `try` at
  `sync_staging_handler.py:386-400`: the first record stays, the second is logged, the next sync
  re-detects. No two-Story test.
- **Parked setup Story:** handled. `parked → merged` is in `RUN_STATE_MOVES`; the parked cap counts
  only `PARKED` (test added).
- **Merged setup Story with no PR number:** handled; `pr` is omitted. No assertion pins the absence.

## Findings

### 1. [medium] A kept setup branch's record dies in the loop refresh, so the next dispatch answers `CF610`

- **Changed surface:** `dispatch_story_usecase.py:154-157`

  ```python
  if created is not None:
      self._remove_created(worktree, created, delete_branch=new_branch or not owned)
  if not keep_record:
      self._forget_worktree(command, worktree, _worktree_kind(story.kind), document)
  ```

  `_remove_created` (`:351-356`) removes the worktree, then returns without the branch when
  `delete_branch` is False. `keep_record` is True for a branch that `worktrees.json` already gives to
  the Story (`:143`).
- **Trigger:** a setup Story whose branch and record predate the attempt and whose worktree is absent
  or was just trashed by `_worktree` (`:240-242`), then a launch failure (`NAME_TAKEN`, a tmux or
  `claude` `OSError`). The test at `test_dispatch_story_usecase.py:853` seeds exactly that state.
- **Evidence (probe):** after the failure the record names the worktree and the branch is still at
  `OTHER_SHA`; one `RefreshWorktreesUseCase.execute()` sees the folder gone
  (`refresh_worktrees_usecase.py:101` `if not (worktree / ".git").exists(): return None`) and writes
  `{"worktrees": []}`; the next `execute` raises
  `CF610 … the setup branch … already exists and no record gives it to Story 4-3`.
- **Consequence:** R11 returns for this corner. AC 3's "the next dispatch of that setup Story starts"
  fails. In the runner the refresh is the first `loop` entry and the reconcile the third
  (`delivery_module.py:24-30`), so the retry always runs after the record is gone. The new test
  (`:879`) dispatches again without that refresh, so it proves nothing about the loop.
- **Disposition:** `patch`. When the branch and its record are kept, leave the worktree in place so
  the record stays valid and the next dispatch reuses it; or make the refresh keep an entry whose
  branch still exists; or re-record the kept branch with a live path. Add one
  `RefreshWorktreesUseCase.execute()` between the failure and the second dispatch in the test.

### 2. [low] A failed `worktree_remove` on a new branch still forgets the record

- **Changed surface:** `dispatch_story_usecase.py:351-360` plus `:156-157`.
- **Trigger:** `git worktree remove --force` refuses (a locked admin entry, a permission or mount
  fault) on a branch this attempt created. `delete_branch` is True, so `branch_delete` runs; real git
  refuses a branch checked out in the surviving worktree. `keep_record` is False for a new branch, so
  `_forget_worktree` drops the entry.
- **Consequence:** the branch and worktree stay, no record gives the branch to the Story, and the next
  dispatch answers `CF610` for good. `FakeGit.branch_delete` deletes a branch that is still checked
  out, so the new test cannot show this; the finding is an inference from `git branch -D`'s refusal.
- **Disposition:** `patch` or accept. Forget the record only when both the worktree removal and the
  branch delete succeeded; otherwise keep it (the next dispatch's `_trash` handles the leftover).

### 3. [low] The notice count is cut when the unit id is long

- **Changed surface:** `announce_release_usecase.py:110-113`:

  ```python
  named = ", ".join(self._setup_name(story) for story in open_setup[:2])
  if len(open_setup) > 2:
      named += f" and {len(open_setup) - 2} more"
  ```

  `inbox.summary` (`:15-17`) then cuts the whole text at 200 characters, from the end.
- **Trigger:** three or more open setup Stories whose two names plus the count pass 200 characters
  together with the unit id. Probe: unit `spec-factory-reliability` and `todo-cli.setup-*` with PRs
  stores `… (PR #82) and 1 m`; the UAT unit `spec-todo-cli` stores `… and 1 more. Read .` (191/200).
- **Consequence:** the DM loses the count, the one fact the fix says represents every open setup
  Story, and reads a truncated word.
- **Disposition:** `patch` or accept. State the count before the two names (the r1 report's other
  option) or bound `named` by the space left: `Still open: 3 setup Stories (todo-cli.setup-readme
  PR #80, todo-cli.setup-gitignore PR #82, …)`. The real UAT unit fits today.

## Claim check

- **`report-builder-9-16-fix1.md`, R1-16-9:** "a pre-existing recorded branch keeps its commits, its
  record and its next dispatch". The record and the next dispatch are lost after the loop's refresh
  (finding 1). Confidence high.
- **`dispatch_story_usecase.py:343-349`:** "so the next dispatch reuses it instead of answering
  `CF610`". True only while no refresh runs between the failure and the retry. Confidence high.
- **`announce_release_usecase.py:104-105`:** "the count still represents every Story the DM has to
  report". Falsified for a long unit id (finding 3). Confidence medium.
- **R1-16-2's** "the cleanup removes the worktree this attempt made": true; the gap is what happens to
  the kept record after it.

## Gates

- `ruff format --check` and `ruff check` on the four changed modules: pass.
- The five changed test modules (`dispatch`, `sync`, `announce`, `execute_request`, `can_claim`):
  `488 passed`.
- The builder's full `6987 passed` was not re-run here; the UAT has not run.
