# Verifier report — Story 9.16

Session `verifier-9-16`, final round. Branch `feat/epic-9-reliability`, head `44ed3f86` (final fix), base
`01d4dc64`. Read-only. The four gates and the mutants ran on a pristine `git archive` of `44ed3f86` in
`/tmp/verify-9-16-final`, removed after the run; the live tree was not used because a 9.15 build is writing it.

## Gates on the pristine archive

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1176 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6989 passed, 4 warnings in 425.79s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37 / pass 37 / fail 0` |

Counts match `report-builder-9-16-fix2.md` and the spec `## Verification`.

## Round 2 rows

| Row | Code | Test (green on the archive) |
| --- | --- | --- |
| R2-16-1 | On a failed launch, a setup branch is deleted unless **another** Story's record names it; a same-Story record no longer protects a branch whose worktree is gone (`dispatch_story_usecase.py:137-166, 355-386`) | `test_should_delete_a_recorded_branch_when_its_worktree_was_absent_and_the_launch_fails` runs the real `RefreshWorktreesUseCase` between the two dispatches and asserts the second dispatch succeeds |
| R2-16-2 | The notice states `N setup Stories (and N more)` before the names, so the count survives the 200 cut (`announce_release_usecase.py:101-114`) | `test_should_represent_every_open_setup_story_when_three_are_open` uses three real long ids and asserts `3 setup Stories`, `and 1 more`, and the first id; the vacuous length assert is gone |
| R2-16-3 | `_add_done_setup_stories` adds a setup Story whose status-only `done` is on the merged tree while its run is not `merged`; the next sync writes the same key (`sync_staging_handler.py:360-440`) | `test_should_write_the_lost_merged_state_on_the_next_sync` fails the first append, runs two more syncs, asserts `MERGED` with exactly one `merged` record |
| R2-16-4 | Folded into R2-16-3; the one-sync fault test that could not prove a retry is removed | Same test |
| R2-16-5 | A failed `worktree_remove` returns False, keeps the branch and its record; only a removed worktree frees `_forget_worktree` | `test_should_keep_the_record_when_the_worktree_removal_fails`: ref kept, record kept |
| R2-16-6 | A partial `worktree_add` removes the worktree, then deletes the branch; `candidate` comes from `intended`; the hand-merge docstrings are corrected; a closed setup PR gets its own `CF101` text | `test_should_delete_the_branch_when_worktree_add_fails_after_creating_it` (removal call asserted), `test_should_name_the_closed_setup_pr_when_it_is_asked_to_merge` (`closed`, no AD-24 line) |
| R2-16-7 | The untouched-branch test proves the moved `main` landed | `test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main` asserts `other.txt` is on `staging` |

The prior round's surviving `not owned` mutant is closed: the setup path no longer uses that clause, and its
replacement (`_other_story_owns`) runs on the tested failure path, where it answers False and the branch is
deleted. Its True branch (another Story records the branch) is not separately tested; `_check_setup_branch`
refuses two Stories on one setup branch earlier, with `PLAN_INVALID`.

## Mutants (pristine archive, each red, archive removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| Keep the branch (`delete_branch = False`) | `test_should_delete_a_recorded_branch_when_its_worktree_was_absent_and_the_launch_fails` | red at `:876`: `refs/heads/setup/…` still in `FakeGit.refs` |
| Drop the count (`more = ""`) | `test_should_represent_every_open_setup_story_when_three_are_open` | red at `:171`: no `and 1 more` |
| Drop the retry (`_add_done_setup_stories` call removed) | `test_should_write_the_lost_merged_state_on_the_next_sync` | red: run stayed `VALIDATING` after two more syncs |

## Design and records

- **No design change beyond C1–C4.** `git diff 01d4dc64..HEAD -- designs/` is empty; neither fix commit
  touches a design file.
- **`check_states.py`:** `Story run state: table 25 edges, diagram 25 edges`; Help Request `4/4`;
  Escalation `5/5`; exit 0.
- **No new record kind, schema or catalog change** between `01d4dc64` and `HEAD`; the new write path still
  emits `run.state-changed` with fields already in `P_RUN_STATE.schema.json`.
- UAT case and `test-plan.md:644` are unchanged by the fix commits.

## UAT

`TC-9.16-01` remains `NOT RUN` in the case and at `test-plan.md:644`; no fixture or case change landed. The
leader records that the final journey covers this Story's ACs
(`current-situation-epic-9-reliability.md:8-10`), so no separate run is owed. The case stays the reference
scenario for that journey: `factory-lab` court, three `kind: setup` Stories, two User merges on `main`, a
live-Dev claim, the unit `SPEC.md`, and the Release notice.

## Verdict

**PASS.** Four gates green on a pristine archive of `44ed3f86`, every R2 row has a green test that asserts
the repaired behavior, all three requested mutants are red, design is C1–C4 only, `check_states.py` and the
record contract are unchanged, and UAT is covered by the final journey.
