# Blind Hunter — Story 9.16, round 1

Content: unified diff `4ee21aff...01d4dc64` on `feat/epic-9-reliability`, read at `01d4dc64`.
Context read: `spec-9-16`, `plan-9-16.md`, AD-7 (:244, :260), AD-11, AD-23, RD-11, the approved
`sprint-change-proposal-2026-12-07-9-16-release-docs.md`, the canon `designs/README.md:180`.

Finding floor: diff is 257 kB → `min(floor(sqrt(257) + 1), 10)` = `min(17, 10)` = **10**. Listed: 12.

Severity: **high** breaks an AC; **medium** product defect or false pass; **low** everything else.

Two probes ran in `/tmp`, both removed after:

- `test_probe_s9_16_merge.py` — a setup branch with **no commit of its own** (created at `main`, the Dev
  never committed) plus a later `main` move. Result: the run became `merged`.
- `test_probe_s9_16.py` — a dispatch whose `staging` holds the unit file but no Story spec. Result: the
  unit file was **not** copied.

## Findings

1. **high — an untouched setup branch is closed as `merged` when `main` moves.**
   `sync_staging_handler.py:317-319`
   ```python
   if base == tip:
       # The branch tip is an ancestor of `main`: a normal merge, not only a squash.
       return True
   ```
   A setup branch created at `origin/main` and never committed to has `tip == base` (its merge base with
   `main`), so this returns True for a branch whose PR does not exist and was never merged. The new write
   then moves the run to `merged` and `_done_on` writes the spec `done`:
   `sync_staging_handler.py:298-301`. Probe `test_probe_s9_16_merge.py` reproduced it: `Run(4-2,
   merged, ..., pr=None)` with only an unrelated `5-1: another story` commit on `main`. Effect: the Story
   leaves the parked cap, is no longer "open" for the release notice (`release_report.py:44`), and the
   Release report claims a unit complete while its setup work never landed — the R14 class of defect, now
   final instead of stuck. Violates AC1's Given ("the sync after the User merged a Setup PR"). The
   `done` half is pre-existing; this Story makes it terminal. Fix: require proof the branch carried a
   commit of its own (e.g. `tip != run.sha`, the claim's `main` start), or drop the `base == tip`
   short-circuit and rely on `_merged_pr`/subjects.

2. **medium — the unit spec is skipped whenever the Story spec is not found exactly once.**
   `dispatch_story_usecase.py:372-376`
   ```python
   found = spec_paths(self._git.ls_tree(self._home.work, REMOTE_STAGING_BRANCH), story.id)
   if len(found) != 1:
       return
   self._copy_staging_file(worktree, found[0])
   self._copy_staging_file(worktree, unit.path)
   ```
   The `return` is before the unit copy, so a setup Story with no Story spec (or two) gets no unit spec
   either — the exact `SPEC.md` gap of R7, which AC4 exists to close. The docstring's "the Dev never
   starts without its design" is false on that path. Probe `test_probe_s9_16.py` reproduced it. Fix: copy
   `unit.path` before the Story-spec guard, or move the guard inside the Story copy. Test
   `test_should_copy_the_unit_spec_untracked_when_a_setup_story_dispatches` only covers both present.

3. **medium — a failed run-state append fails the whole sync after the push landed.**
   `sync_staging_handler.py:384-394` appends inside the per-Story loop; only `RunMoveRefused` is caught
   (`:369-371`). `JsonlRecordRepository.append` raises `FactoryError` (`REQUEST_ID_REUSED`) and `OSError`
   on an IO fault. `_write_merged_states` runs *after* the push (`:225-227`), and `execute` turns any
   `FactoryError` into the health problem `sync:main-staging` and a refused command (`:106-109`). So one
   bad run record makes a sync that pushed successfully report failure, and every later loop refuses the
   same way. The docstring's "one bad run never fails the sync" (`:359-360`) is not implemented. Fix:
   wrap the `append` in the same guard, or write outside the merge's error path.

4. **medium — the runner-written `merged` move takes no cost reading (AD-13).**
   The other `merged` writer does: `execute_request_usecase.py:1305` `self._cost(story_id, RunState.MERGED,
   MERGED_STATE…)` inside `_merged`, and AD-13 says the runner takes a reading "at every run-state
   change". `_write_merged_states` writes only the record; `runs/<story>/cost.jsonl` never gets the final
   state's reading, and `_summarize` (FR-23) never runs. Fix: send `RecordRunCostCommand` and
   `SummarizeStoryCostCommand` from the sync's `bus`, keyed as `_merged` does.

5. **medium — a setup Story closed by the sync leaves the Progress Board column unmoved.**
   `_board_merged` is called only when `_merged(...)` returned True, i.e. when the merge request wrote the
   record: `execute_request_usecase.py:1159-1161`. In the R14 order (sync closes the run, the DM asks
   afterwards) `_merged` returns False at `:1282-1287` and the board keeps the old column forever. The
   sync path has no board write at all. AD-11's board sync therefore misses every setup Story the new
   path closes.

6. **medium — a setup Story closed by the sync never rings its retrospective.**
   `_retro` has two senders only: `execute_request_usecase.py:1343` (the merge answer) and
   `set_run_state_usecase.py:232` (a role's move). `_write_merged_states` sends neither. When the unit's
   last Story in plan order is the setup Story (RD-11 keeps `last_story_of_unit` unchanged,
   `plan_lookahead.py:19-25`), the unit's retrospective fires only if the DM later asks to merge an
   already-merged PR. `done` plus `merged` is the fact that should ring it; the sync does not.

7. **low — the branch leak the cleanup exists for is still possible inside `_create`.**
   `dispatch_story_usecase.py:136-144` sets `created` only after `_worktree` returns, but `_create`
   creates the branch at `:322` `self._git.worktree_add(self._home.work, worktree, branch, start)` and
   returns after it. A `worktree_add` that fails after creating the branch leaves `refs/heads/setup/…`
   with no cleanup (`created is None`), and `_check_setup_branch` then refuses that Story forever with
   CF610 — R11 again. Fix: return/signal the created branch before the add, or on failure check
   `_branch_missing` for the candidate and remove it.

8. **low — the open setup PR's `CF101` misnames the reason.**
   `execute_request_usecase.py:1217-1220` says "comes from `<branch>`, not from `story/<id>-…`; a Story PR
   merges the Story it names". For an open setup PR the true reason is AD-24 ("only the User merges to
   `main`"); the DM reading this retries the same request. The message should name the setup branch and
   say the runner never merges to `main`.

9. **low — the new DM skill check names a command that cannot answer liveness.**
   `skills/factory-delivery-manager/SKILL.md:111-113`
   ```
   Lab only when that Lab's Dev session is idle: `celestia worktree list` shows no live Dev worktree, or the
   ```
   `agent.worktree.list` returns `path, owner, lab_id, story_id, branch, head, dirty`
   (`agent_command_catalog.py:1013-1025`) — no session or liveness field, and the worktree stays after the
   Dev ends. The DM can use only the second clause. Fix: name a fact the runner exposes (the session's
   `build-result`, or an idle check in `celestia status`) or drop the clause.

10. **low — the parked-cap test cannot fail for the AC it names.**
    `shared/domain/rules/test_can_claim.py:244-253` builds one parked and one `RunState.MERGED` run and
    asserts no refusal. `can_claim` already counted only `PARKED` before this Story, so the test passes on
    the old tree; no mutant kills it, and AC1's "the Story no longer counts toward the parked cap" is
    proved by the sync test alone (which does not check the cap). Keep it as a characteristic test, or
    move it to an integration test that syncs a parked Story and then claims into the Lab.

11. **low — the record's `sha` means something else than the other `merged` writer's.**
    `sync_staging_handler.py:227` passes `self._git.ref_sha(merge, HEAD) or head`; `HEAD` is the staging
    tip after the merge, and the `or head` fallback is `main`'s head. `_merged` records the PR's graded
    SHA. A consumer that compares `merged` records by `sha` gets the staging tip for a setup Story and the
    PR head elsewhere; `P_RUN_STATE.schema.json` describes `sha` as "the validated, reviewed or graded
    SHA". Also, a `ref_sha` fault would write `main`'s head as the state's SHA. Write the PR head (the
    setup branch tip) instead, and keep the fallback out.

12. **low — the replay test does not isolate the guard it claims.**
    `test_should_write_no_second_merged_record_when_the_same_sync_runs_again` is defended three ways
    (the `MERGED` skip at `:365`, the missing `MERGED → MERGED` row, and `append`'s request-id match). It
    would stay green if the state skip were deleted, so the key/dedupe contract is untested. Neither
    setup-merge test asserts the record's `pr`, nor that the setup worktree is kept on the AC2 path though
    the docstring promises it (`execute_request_usecase.py:1157-1158`).

## Checked, no defect found

- A merge request for an **open** setup PR still answers `CF101` (`setup_merged` needs `merged_at`); a
  merged PR from a `setup/` branch not recorded for the Story also answers `CF101`.
- The sync never writes `merged` with no push while staging lacks the merge: the push is skipped only when
  `HEAD == staging_sha`, which means staging already holds `main`'s merge (crash recovery).
- A parked, claimed, building, reviewing or grading run reaches `merged`; the six rows are `runner`-owned
  and the Dev's move is refused (`test_run.py`). No role can write `merged`.
- Only setup Stories reach the sync write (`story.kind != SETUP` skip, `:287-289`).
- `_copy_staging_file` keeps an existing unit spec (no overwrite); a `..`/absolute `unit.path` cannot
  read outside the tree because `file_at` asks git for `staging:<path>`.
- `ready_units`: a unit with only setup Stories is not ready; an open setup is named in plan order; a
  later setup merge keeps `story_count` and writes no second notice. `kind` has only feature/fix/setup,
  so `!= setup` matches AC5's "feature and fix".
- The retro's own condition is untouched (the diff changes no retro rule).
- `worktree_remove --force` is safe on the merge path: `_remove_story_worktree` still checks `status` and
  `worktree_ignored` and a live Dev first (`execute_request_usecase.py:1570-1586`).
