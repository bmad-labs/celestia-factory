# Triage — Story 9.4, round 1

Base `48d90174`; reviewed head `52d9c01f`.
Sources: `report-verify-9-4-r1.md`, `review-blind-hunter-r1-s9-4.md`,
`review-edge-cases-hunter-r1-s9-4.md`, `review-verification-gap-finder-r1-s9-4.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| U1 | all four | high | A refused sync saves the new `main` head in the watch cursor; the documented `request sync-staging` retry sees `previous == head` and never writes the merged Setup Story's `done`. | Track the last **successful** sync, or scan `main` commits `staging` does not hold. Test refusal → hand-merge → retry writes the `done` and pushes once. |
| U2 | blind, gap | high | The Protected hook's "own spec" exception is not branch-gated, so a setup PR can carry its Story spec; `story_pr_offenders` checks only `sprint-status.yaml`. | Deny the Story's own spec on a `setup/` branch in the hook, and include spec files in the setup PR offenders. Tests. |
| U3 | edge | high | `_grade_base` uses `origin/staging` for every PR; a Setup PR targets `main`, so the diff includes unrelated commits and flags files the PR never touched. | Base per PR kind: `main` for setup, `staging` otherwise. Test a diverged `staging`. |
| U4 | edge, gap | medium | A quick-flow Setup Story has no sprint line, so the sync returns before writing its spec `done`. | Write the spec status line when the Story is quick-flow. Test. |
| U5 | edge | medium | Two Setup Stories with one slug share `setup/<slug>`, the second worktree and PR. | Include the Story id in the branch, or refuse a duplicate slug. Test. |
| U6 | edge | medium | A plan title edit after claim changes the slug and trashes a live Setup worktree. | Reuse the recorded worktree by Story id; a slug change never moves a live worktree. Test. |
| U7 | gap | medium | The `done` commit's status-only proof is path-restricted, so a third file could ship unseen. | Refuse any path outside the status lines. Test a third file. |
| U8 | gap | medium | AC5's `fix` kind is untested; the Escalation id distinctness is untested. | Two tests. |
| U9 | edge | low | `branch_is_ours(setup=True)` accepts any `setup/*`; an unguarded `commit_subjects` failure refuses the sync after its merge. | Match the Story's slug; guard the subject read. Tests. |

## Note

The refused-sync stall (U1) is the blocking AC3 failure; U2/U3 are the other highs.
