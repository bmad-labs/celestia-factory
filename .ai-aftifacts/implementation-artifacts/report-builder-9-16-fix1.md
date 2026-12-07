# Builder fix report — Story 9.16 round 1

Base `01d4dc64`. Triage `triage-9-16-r1.md`; reviews `review-blind-hunter-r1-s9-16.md`,
`review-edge-cases-r1-s9-16.md`, `review-verification-gap-r1-s9-16.md`, `report-verify-9-16.md`.

## Rows

| Row | Fix | Test |
| --- | --- | --- |
| R1-16-1 | `_branch_content_merged` answers False when `base == tip`; the merged-PR proof decides. A normal merge whose squash commit has the branch tip's hash now needs the PR state, so two fixtures gained a merged-PR fake and a claim record. | `test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main` |
| R1-16-2 | The cleanup removes the worktree this attempt made; the branch is deleted only when new or unowned. A reuse that fails keeps its `worktrees.json` record, so the next dispatch reuses it instead of `CF610`. | `test_should_dispatch_the_setup_story_again_when_a_reused_launch_fails_once` |
| R1-16-3 | R14's pair seeded (`spec done`, run `validating`) and proved to move to `merged`. | `test_should_write_the_merged_run_state_when_the_setup_spec_already_says_done` |
| R1-16-4 | The notice names two open setup Stories and `and N more`, before the path; the summary stays within 200. | `test_should_represent_every_open_setup_story_when_three_are_open` |
| R1-16-5 | The unit spec is copied before the Story-spec guard, independently of it. | `test_should_copy_the_unit_spec_when_the_story_spec_is_missing` |
| R1-16-6 | A failed `run.state-changed` append after the push is logged per Story; the sync still succeeds and the next sync retries the same key. | `test_should_keep_the_sync_when_the_merged_state_cannot_write` |
| R1-16-7 | Accepted, no code. The sync's `merged` write is status-only: it sends no `RecordRunCostCommand`/`SummarizeStoryCostCommand`, writes no board column and rings no retro. The merge-answer path keeps its cost, board and retro calls; the retro rule is unchanged (spec:181-184). If the board/cost should follow every `merged` move, that is a later Story. | — |
| R1-16-8 | `_create` deletes a branch that `worktree_add` made before failing; the open-setup `CF101` names AD-24; the DM skill drops the liveness claim the worktree list cannot answer; the parked-cap test counts a lab holding two parked Stories and one `merged`; the merged record's writer and `sha` are asserted; the deleted-branch test asserts `pr`; the setup merge answer keeps its worktree; two docstrings match the code. The `sha` fallback is kept and pinned to the pushed `staging` tip. | several, listed below |
| R1-16-9 | Folded into R1-16-2: a created worktree is removed while a pre-existing recorded branch keeps its commits, its record and its next dispatch. | `test_should_remove_the_new_worktree_and_keep_a_recorded_branch_when_the_launch_fails` |

R1-16-8 tests: `test_should_delete_the_branch_when_worktree_add_fails_after_creating_it`,
`test_should_refuse_cf101_when_an_open_setup_pr_is_asked_to_merge` (message),
`test_should_count_only_parked_stories_when_a_merged_setup_story_fills_the_lab`,
`test_should_write_the_merged_run_state_when_the_sync_writes_a_setup_done` (writer, `sha`),
`test_should_write_the_setup_done_when_the_merged_branch_was_deleted` (`pr == 7`),
`test_should_answer_done_when_a_merged_setup_pr_comes_from_the_recorded_setup_branch` (worktree kept).

## Gates

1. `ruff format --check`: `1176 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `6987 passed`.
4. `node --test "installer/**/test_*.mjs"`: `37` pass.

## Mutants (exported copy, each red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| Restore `base == tip → True` | `test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main` | red: the spec became `done` |
| Drop `reuse` from `keep_record` | `test_should_dispatch_the_setup_story_again_when_a_reused_launch_fails_once` | red: no `worktrees.json` entry after the failure |
| Name every open setup Story, no cap | `test_should_represent_every_open_setup_story_when_three_are_open` | red: no `and 1 more` |

## Notes

- No design edit beyond C1–C4; no UAT case or fixture change.
- Two test fixtures that relied on a content-only proof now seed a claim record and a merged-PR fake,
  because `base == tip` alone is no longer accepted.
- `sha` still carries the pushed `staging` tip, not the PR head; kept per R1-16-8 and pinned in the
  sync test.
