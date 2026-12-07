# Story 9.17 round 2: leader triage (final)

Base `af45f4e0`. Reports: `review-blind-hunter-r2-s9-17.md`, `review-edge-cases-r2-s9-17.md`,
`review-verification-gap-r2-s9-17.md`, `report-verify-9-17.md`.

| # | Source | Finding | Fix |
| --- | --- | --- | --- |
| R2-17-1 | BH high, EC M3 | The watch reads the issue state before the new comments, so a User answer followed by a close is dropped: the close is written, the inbox is empty. The new test's cursor hides it. | Read and process the new comments first, then the state; a close after an answer still writes the `user-reply`. Test the answer-then-close. |
| R2-17-2 | BH/EC M1 | `_escalate_silver`/`_reopen_silver` fall back to the last issue; after a User close, a new-SHA grade comments on the closed issue and opens none. | If the issue was closed by the User, open a new issue for the new SHA; test. |
| R2-17-3 | EC M2, verifier F2 | The ask-then-close has no close retry; the same-SHA early return leaves two open Silver records forever. | Retry the close on the next loop; test a failed close then the retry. |
| R2-17-4 | verifier F1 | `_reopen_silver` reopens after a merge/User close, not only after a supersede. | Gate the reopen to the supersede case; test. |
| R2-17-5 | VG medium | `GitHubGhApi.issue_state` is only fake-tested; the real `gh issue view --json state` read is unpinned. | Add the real-command test (argv + parse); test the User-closed path through it. |
| R2-17-6 | BH medium | The reopen test pins "no new issue", not the ask; the `comment_once` no-op mutant stays green. | Assert the ask on the new issue. |
| R2-17-7 | lows | The spec AC 2 map names the renamed merge test; `open_silver_escalations` is production-dead; the watch docstring; the proposal "Applied" vs the recorded approval. | Fix the docs; delete the dead helper or say why; record the proposal status. |

After: four gates; mutants for R2-17-1, R2-17-2, R2-17-3; commit; verifier re-run; then close 9.17 (UAT/journey covers the live).
