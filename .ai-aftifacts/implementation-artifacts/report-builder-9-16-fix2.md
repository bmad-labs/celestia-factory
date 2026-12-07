# Builder fix report — Story 9.16 round 2

Base `13f41314`. Triage `triage-9-16-r2.md`; reviews `review-blind-hunter-r2-s9-16.md`,
`review-edge-cases-r2-s9-16.md`, `review-verification-gap-r2-s9-16.md`, `report-verify-9-16.md`.

## Rows

| Row | Fix | Test |
| --- | --- | --- |
| R2-16-1 | After the worktree removal the branch is deleted unless **another** Story's record names it. A same-Story record does not protect a branch whose worktree is gone. | `test_should_delete_a_recorded_branch_when_its_worktree_was_absent_and_the_launch_fails` runs `RefreshWorktreesUseCase` between dispatches, then dispatches again |
| R2-16-2 | The notice states `N setup Stories (and N more)` before the names, so the count survives the 200 cut with long ids. | `test_should_represent_every_open_setup_story_when_three_are_open` uses three real long ids and asserts `3 setup Stories`, `and 1 more` and the first id |
| R2-16-3 | `_add_done_setup_stories` adds a setup Story whose status-only `done` is on the merged tree while its run is not `merged`; the next sync writes the same key. | `test_should_write_the_lost_merged_state_on_the_next_sync` fails the first append, then runs two more syncs and asserts `MERGED` with one record |
| R2-16-4 | Folded into R2-16-3; the old one-sync fault test is replaced. | Same test |
| R2-16-5 | A failed worktree removal keeps the record; only a removed worktree frees `_forget_worktree`. | `test_should_keep_the_record_when_the_worktree_removal_fails` |
| R2-16-6 | A partial `worktree_add` removes the worktree, then deletes the branch; `candidate` comes from `intended`; the hand-merge docstrings are corrected; a closed setup PR gets its own `CF101` text. | `test_should_delete_the_branch_when_worktree_add_fails_after_creating_it` (removal first), `test_should_name_the_closed_setup_pr_when_it_is_asked_to_merge` |
| R2-16-7 | The untouched-branch test proves the sync merged the moved `main`. | `test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main` asserts `other.txt` is on `staging` |

## Gates

1. `ruff format --check`: `1176 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `6989 passed`.
4. `node --test "installer/**/test_*.mjs"`: `37` pass.

## Mutants (exported copy, each red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| Keep every created branch (`delete_branch = False`) | `test_should_delete_a_recorded_branch_when_its_worktree_was_absent_and_the_launch_fails` | red: the branch stayed in `refs` |
| Drop `(and N more)` from the notice | `test_should_represent_every_open_setup_story_when_three_are_open` | red: no `and 1 more` |
| Drop `_add_done_setup_stories` | `test_should_write_the_lost_merged_state_on_the_next_sync` | red: run stayed `VALIDATING` after the retry |

## Notes

- No design edit, no UAT case or fixture change.
- The retry reads the status-only `done` on the merged tree; it needs no GitHub read, so a lost append
  recovers on the next sync.
- `deferred-work.md` untouched; UAT `TC-9.16-01` remains the leader's run.
