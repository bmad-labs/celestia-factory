# Review — Edge Cases Hunter, Story 9.16, round 1

Diff `4ee21aff...01d4dc64` on `feat/epic-9-reliability`, read at `01d4dc64`. Lens: list the reachable
paths that lack handling. No edits. Both probes ran in `/tmp` and were removed.

Context read: `spec-9-16`, `plan-9-16.md`, `report-builder-9-16.md`, `epics.md:2571-2596`, AD-7, AD-11,
AD-23, RD-11, `designs/README.md:180`, `run-states.puml`.

## Verdict

FAIL. One high, three medium, seven low. The high one re-opens R11 for a setup Story that is dispatched
again after any launch failure: the branch stays and its `worktrees.json` record is dropped, so the next
dispatch answers `CF610` for good. The test that names this corner never reaches the launch.

## What was checked

- Every hunk of the 26 changed files. Every call site of `live_lab_dev`, `branch_delete`,
  `worktree_remove`, `ready_units`, `_merged_pr`, `_forget_worktree`.
- **Probe A** (`/tmp`, removed): the test fixture of
  `test_should_keep_a_branch_that_existed_before_when_the_launch_fails` with no `worktrees.json` entry.
  First dispatch answers `CF610 … already exists and no record`, the bus is never called, and
  `worktree_remove` is never called. The test passes on that error, not on the launch refusal it names.
- **Probe B** (`/tmp`, removed): the same fixture with the setup branch recorded. The first dispatch
  fails `CF603` (`NAME_TAKEN`); afterwards `refs/heads/setup/…` is still present and the record is
  `{"worktrees": []}`; the second dispatch answers `CF610`.
- **Probe C** (`/tmp`, removed): `summary()` over the notice with three open setup Stories of realistic
  ids (`todo-cli.setup-*`, PR #80-82). 309 chars cut to 200; `todo-cli.setup-pr-template` is absent, and
  the item stores only `summary(text)` (`announce_release_usecase.py:88`).
- Pure-rule checks: `ready_units` names the open setup Stories in plan order; a setup-only unit answers
  `[]`; `last_story_of_unit` answers True for a setup Story that is last in plan order.
- The four gates were not re-run here; the builder's report claims green. The UAT has not run.

## Findings

### 1. [high] A failed launch on a re-dispatch keeps the setup branch and drops its record

- **Changed surface:** `dispatch_story_usecase.py:150-153`:
  `if created is not None and new_branch: self._remove_created(...)` then
  `self._forget_worktree(command, worktree, _worktree_kind(story.kind), document)`.
  On a re-dispatch `reuse` is True, so `created` stays None and `new_branch` is False; nothing is
  removed, and `_forget_worktree` (`:435-455`) then drops the Story's entry.
- **Trigger:** the setup Story already has its branch and record (a normal re-dispatch after a failed
  validation), and the launch fails for any reason the pre-check cannot see: a `NAME_TAKEN` race, a
  tmux or `claude` `OSError`, a registry entry not yet written.
- **Consequence (probe B):** the branch is still on the repository and no record gives it to the Story.
  The next dispatch raises `CF610` at `_check_setup_branch` (`:186-208`) before any git step, for good.
  This is R11's `setup/add-github-pull-request-template-md` state, and AC 3's "the next dispatch of that
  setup Story starts" fails. A feature Story is immune: its branch carries the Story id.
- **Demonstration:** keep the entry when the branch is kept, or remove the worktree and keep the branch
  recorded. Probe B shows the current code answers `CF610` on the second dispatch.
- **Disposition:** `patch`. When the branch is not deleted, do not forget the entry (or re-record the
  existing one). Add the second-dispatch assertion to the existing test.

### 2. [medium] `test_should_keep_a_branch_that_existed_before_when_the_launch_fails` is a false pass

- **Changed surface:** `test_dispatch_story_usecase.py:828-849`.
- **Existing test evidence:** with no `worktrees.json` entry, `_check_setup_branch` raises `CF610`
  before `_worktree` and `_launch` (probe A: bus empty, `worktree_remove` absent). The test asserts only
  `pytest.raises(FactoryError)`, the unchanged ref and the absent `worktree_remove` call, so it passes.
  The behavior in its name has no proof, which is why finding 1 shipped.
- **Missing verification:** seed the recorded setup branch as well, assert the failure code is
  `NAME_TAKEN`, and assert a second dispatch either dispatches or fails with a reason that is not
  `CF610`.
- **Disposition:** `patch`, together with finding 1.

### 3. [medium] The notice summary cuts open setup Stories past 200 characters

- **Changed surface:** `announce_release_usecase.py:101-108` builds the text, then
  `:88` stores `summary(text)`; `inbox.py:12-17` cuts at 200 and the item keeps no longer copy.
- **Trigger:** three or more open setup Stories with realistic ids. Probe C: the third Story
  (`todo-cli.setup-pr-template`, the one R24 is about) is dropped, and it never reaches the DM.
- **Consequence:** the DM writes the Release report missing an open setup Story and its PR, while the
  design says "each open setup Story and its PR"
  (`designs/09-story-pipeline/README.md` new paragraph; `modules.md` new `AnnounceReleaseUseCase` row).
  AC 5's "lists the open setup Story and its PR" holds only for one or two short ids.
- **Demonstration:** a fourth open setup Story also displaces the clause after the list.
- **Disposition:** `patch`. State the count and name the tip's SHA first, then name the setup Stories
  in a record the DM reads by `ref`, or put the list in the item's detail rather than the summary.

### 4. [medium] A setup merge now rings the retro, and a setup-last plan rings it early

- **Changed surface:** `execute_request_usecase.py:1161-1167`. `_retro(story_id, "merged")` sits
  outside the `_merged` guard, so every setup merge answer sends `AnnounceRetroCommand`.
  `plan_lookahead.last_story_of_unit` (`:19-28`) ignores other Stories' statuses.
- **Trigger:** a unit whose last Story in plan order is a setup Story, merged while a feature Story of
  that unit is still open. Before this diff a setup PR never reached `_answer_merged`, so no retro was
  ever rung from it.
- **Consequence:** the DM starts a retrospective before the unit's features are done. The spec says
  the retro keeps its own trigger and "do not change the retro" (`spec-9-16:181-184`).
- **Demonstration:** probe on `last_story_of_unit` with `[6-1 done, 6-4 in-progress setup]` answers
  `True` for `6-4`.
- **Disposition:** `patch`. Ring the retro only for a non-setup Story, or require every non-setup Story
  of the unit to be `done` before a setup Story can end it.

### 5. [low] The unit spec is gated on the Story spec being found

- **Changed surface:** `dispatch_story_usecase.py:364-376`: `if len(found) != 1: return` runs before
  `self._copy_staging_file(worktree, unit.path)`.
- **Trigger:** a setup Story whose spec path is ambiguous (0 or 2 matches) in `origin/staging`, so
  `spec_paths` cannot pick one.
- **Consequence:** AC 4's "it holds the unit's `SPEC.md` untracked" fails in that state, even though
  the unit spec is unrelated to the Story spec's ambiguity. `plan` §7 does not name this coupling.
- **Disposition:** `patch`. Copy `unit.path` before the Story-spec guard, or independently of it.

### 6. [low] `merged` can be written with no `done` commit, and the run is then unclaimable

- **Changed surface:** `sync_staging_handler.py:296-301` appends the Story to `merged` for every found
  Story, and `:395-413` `_done_on` returns without writing when `spec_paths` is not exactly one or the
  spec and sprint need no change.
- **Trigger:** an ambiguous spec path in the merged tree (0 or 2 specs) for a merged setup Story.
- **Consequence:** the run is `merged` while the spec stays open. The sync does not disagree with
  GitHub, but the Release stays held and the run cannot be claimed again: the canon has no
  `(merged, claimed)` row, so a fresh claim answers `CF302`.
- **Disposition:** `patch`. Write the run `merged` only when the Story's status is `done` after
  `_done_on` (read it back), or log a health problem when the pair disagrees.

### 7. [low] A record write after the push can fail the sync it just completed

- **Changed surface:** `sync_staging_handler.py:227` calls `_write_merged_states` after the push;
  `:368-391` catches only `RunMoveRefused` from the move. `Record.create` and
  `self._records.append` are unguarded.
- **Trigger:** a storage or schema error on the append (disk full, a request-id clash), after the push
  landed.
- **Consequence:** the command refuses and `execute` (`:104-110`) files `sync:main-staging` for a sync
  that moved `staging`. The next loop converges, but the DM reads a false refusal. The docstring's
  "one bad run never fails the sync" covers only the refused move.
- **Disposition:** `patch`. Catch `FactoryError`/`OSError` per Story, log it, and let the next sync
  retry the same key.

### 8. [low] The setup merge answer overwrites the `run.sha` that `_merged_pr` needs

- **Changed surface:** `execute_request_usecase.py:1161-1169` writes the merged record with the
  request's `sha` (the PR head). `sync_staging_handler.py:340` reads `Run…sha` as the start of the
  `commit_ids` range for the PR proof.
- **Trigger:** the DM's merged-PR request runs before the sync, then the sync's subject and
  branch-content proofs fail (a PR title without the Story id and a deleted head branch).
- **Consequence:** the range starts at a commit that is not in `main` (a squash merge drops it), so the
  PR proof finds nothing and the status-only `done` is never written; the Story stays open with a
  merged run.
- **Disposition:** `patch`. Do not overwrite `sha` on a setup merge, or make `_merged_pr` use the
  claim's `main` SHA from the `claimed` record.

### 9. [low] AC 2 depends on a record that the refresh deletes with the Lab

- **Changed surface:** `execute_request_usecase.py:1217-1218` accepts only the `worktrees.json` branch;
  `refresh_worktrees_usecase.py:99-104` drops an entry whose Lab is `lab.destroyed` or whose folder has
  no `.git`.
- **Trigger:** the DM destroys the Lab (allowed once the setup Story no longer holds it) or removes the
  folder, then asks the runner to merge the setup PR.
- **Consequence:** `recorded` is None and the merged setup PR answers `CF101` again. The sync still
  writes the Story `done` and `merged`, but the DM's request is refused and R14's message returns.
- **Disposition:** `patch` or accept. Accepting is defensible only if `lab-destroy` is never expected
  before the DM's merged-PR request; say so in the docstring.

### 10. [low] A partial `worktree_add` leaves a branch with no cleanup

- **Changed surface:** `dispatch_story_usecase.py:143-152`: `created` is set only after `_worktree`
  returns.
- **Trigger:** `git worktree add -b <branch> <path> <start>` creates the ref and then fails (path
  became a file, a full disk) without rolling the ref back.
- **Consequence:** `created` stays None, so `_remove_created` never runs and the branch survives
  unrecorded; for a setup Story the next dispatch answers `CF610`.
- **Disposition:** `patch` only if git's rollback is not trusted; otherwise record the assumption.
  `branch_delete` is already best effort, so deleting the candidate when the error names that branch is
  cheap.

## Claim check

- **`execute_request_usecase.py:1154-1156`:** "It writes the single move, keeps the setup worktree …
  and never boards the Story as a runner merge." The code calls `self._board_merged(story_id)` at
  `:1163` whenever it writes the move, so the setup Story's board column becomes `Merged`.
  Confidence low: `_board_merged` is the project board, not a run record, and the outcome is arguably
  correct; the sentence still reads as "no board write". Fix the sentence or drop the call.

## Other

- Corner list results not above: 0 or 2 merged setup Stories (loop is fine, untested), push failure
  (tested), run already `merged` (skipped), Story with no run (skipped), PR absent (field omitted),
  parked setup Story (tested), merged PR from an old setup branch (`CF101`), branch name with the
  Story id as a prefix (exact equality; safe), setup branch recorded for another Story (`CF101`/`CF610`),
  live Dev on another Story (refused before git), existing branch (finding 1/2), spec already present
  (skipped), setup Story `draft`/`blocked`/`parked` in a Release (named open), two units (one notice
  each), plan with only setup Stories (`[]`), retro on the last plan Story (finding 4).
- The new `live_lab_dev` check runs before the `done` early return, so a dispatch of an already `done`
  Story now refuses `CF602` while another Story's Dev is live instead of answering `not dispatched`.
  Low impact; the same-Story check already refused in that state.
