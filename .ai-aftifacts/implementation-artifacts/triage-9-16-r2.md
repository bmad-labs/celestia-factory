# Story 9.16 round 2: leader triage (final patch)

Base `13f41314`. Reports: `review-blind-hunter-r2-s9-16.md`, `review-edge-cases-r2-s9-16.md`,
`review-verification-gap-r2-s9-16.md`, `report-verify-9-16.md`.

| # | Source | Finding | Fix |
| --- | --- | --- | --- |
| R2-16-1 | BH high, EC medium | The cleanup keeps a recorded setup branch whose worktree is absent; the loop's `delivery.worktrees` refresh then drops the record, so the retry answers `CF610` forever. The new test retries without a refresh (false pass). | After the worktree removal, delete the branch when no record gives it to **another** Story; a record for the same Story whose worktree is gone does not protect it. Exercise the real `delivery.worktrees` refresh between the two dispatches in the test. |
| R2-16-2 | BH medium | The open-setup notice is still cut for two real long ids; three lose the third Story and `and N more`; the test's `len <= 200` is vacuous and its ids are short. | Build the notice so the count (`and N more`) survives; test three real long ids, assert each id or the count, not only length. |
| R2-16-3 | VG medium | A `merged` record lost when the sync's write failed is never rewritten: the write is gated on this sync having pushed. | Retry a missing `merged` record on a later sync for a Story whose setup run is still not `merged`; idempotent key; test the lost write then the next sync. |
| R2-16-4 | VG medium | The append-fault test never proves the retry its fixture cannot run. | Fold into R2-16-3's test; remove the vacuous one. |
| R2-16-5 | EC low | A failed `worktree_remove` still forgets a new branch's record. | On a failed removal, keep the record and log; test. |
| R2-16-6 | BH/EC lows | A partial `worktree_add` deletes the branch before the worktree removal; the setup `candidate` vs `intended` slug; the hand-merge docstring is false; AD-24 text fires for a closed setup PR. | Fix the cheap ones: delete after removal, the slug, the docstring, the AD-24 text. |
| R2-16-7 | VG low | The untouched-branch test asserts only the seeded run and the pre-push spec; add the positive that the sync merged the moved `main`. | Add the assert. |

After: four gates; mutants for R2-16-1, R2-16-2, R2-16-3; commit; verifier re-run; then close 9.16 (UAT covered by the final journey).
