# Triage — Story 9.3, round 2

Base `074e9df`; reviewed head `e638799`.
Sources: `report-verify-9-3-r2.md`, `review-blind-hunter-r2-s9-3.md`,
`review-edge-cases-hunter-r2-s9-3.md`, `review-verification-gap-finder-r2-s9-3.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| F1 | blind, edge | medium | `read_build_result_usecase.py:230`: the wait is keyed `(story_id, head)`; a re-dispatch reuses the worktree at the same HEAD, so a new Dev inherits the dead attempt's clock and is `blocked` on its first read. | Key the wait by the attempt (`story_id`, `lab_loop`), and clear it when the attempt ends. Test a re-dispatch at the same head. |
| F2 | blind, edge | medium | `_evidence` is keyed by head, so evidence moved earlier in the attempt is lost when the result lands at a later head. | Key the evidence by the attempt and merge each moved list; include it on the result. Test two heads within one attempt. |
| F3 | blind, edge | medium | A proof fault still advances the wait clock, so an outage longer than `build_pr_wait_min` writes a false `blocked: no PR at <head>`. | On a proof fault, move the first sighting to now (the outage is not the Dev's absence). Test a fault past the window. |
| F4 | blind, edge | medium | The stop retry lives inside `_pass` after the `building` check, so a live Dev whose run moved on is never re-stopped. | Retry the stop for any run with a live Dev and a result at `HEAD`, before the `building` check. Test a non-`building` run. |
| F5 | blind | medium | `reconcile_runs_usecase.py:52` and `delivery_controller.py:54` still say the loop reads only runs whose Dev session is gone. | Update both docstrings to the new split. |
| F6 | gap | low | Deleting the `branch_is_ours` guard leaves all 49 tests green. | Add a test where the worktree is on another branch: no result. |
| F7 | gap | low | The Story record says 133 targeted tests (head collects 143) and names no head SHA. | Update the count and the head. |
| F8 | edge | low | A wrong branch waits the clock and is then blamed on the PR. | Optional: a distinct blocked reason when the branch is not the Story branch; otherwise record it. |
| F9 | verifier | low | `01-claim-and-build.puml` draws the hook writing the result; the loop writes it now. | Design sequence update needs the User's approval; record it as a doc clause with the owner `Epic 9 docs batch`. Do not edit the design here. |

## Not fixed in this round

- F8 may be accepted with a note.
- F9 is a design edit and waits for approval.
