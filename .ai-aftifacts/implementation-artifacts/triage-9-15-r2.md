# Story 9.15 round 2: leader triage

Base `7edbe47f`. Reports: `review-blind-hunter-r2-s9-15.md`, `review-edge-cases-r2-s9-15.md`,
`review-verification-gap-r2-s9-15.md`, `report-verify-9-15.md`.

| # | Source | Finding | Fix |
| --- | --- | --- | --- |
| R2-15-1 | BH M2, EC M | `_own_branch` trusts the worktree's live `current_branch`; a Dev checked out on `story/<id>-alt` is accepted, a building move opens for a head no Story PR carries, then a false `blocked`. | Read the branch from `worktrees.json` (the recorded worktree branch), not the live checkout. Test the alt branch. |
| R2-15-2 | BH M1 | A `parked → claimed` or `merging → claimed` no-op push reuses the earlier result id because the counters do not move: no result, DM inbox 0. | Key the move/result by the head **and the claim record id** (not only lab_loop/review_cycle), so a re-claim at the same head writes a new result and rings the DM. Test both transitions. |
| R2-15-3 | VG medium | `_seen_open`'s settle (`announce_setup_ready_usecase.py:155-157`) is untested; it is the production path after a merge (`run.pr` is None). | Test the settle after a merge; the mutant that deletes it must red. |
| R2-15-4 | VG low | `_own_branch`'s `branch_is_ours` guard is unpinned. | Test it. |
| R2-15-5 | VG other, EC L1 | A Dev registry entry with `story_id=None` is not this Story's live Dev, so a claimed run waits until that session ends. | Keep the exact-story match (safe); log one line when a no-story Dev is skipped, and record the limit. Do not widen to any worktree. |
| R2-15-6 | EC L2, BH low | The announce settle is memory-only: after a restart a closed Setup PR is polled every tick forever, and a reopened PR is never announced. | Settle on the PR's own comment marker (`find_comment`) as well as memory; test a restart and a reopen. |
| R2-15-7 | EC L3 | A side-branch push is skipped with no line. | Log one line. |
| R2-15-8 | BH lows | The spec/plan/`modules.md` still state the old key and conditions; the partial-validation test is a tautology; the idempotency test passes without the CF104 catch; no test for a failed cost reading. | Fix the docs and the three tests. |

After: four gates; mutants for R2-15-1, R2-15-2, R2-15-6; commit; verifier re-run; then close 9.15 (journey covers the live).
