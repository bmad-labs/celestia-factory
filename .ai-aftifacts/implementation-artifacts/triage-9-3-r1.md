# Triage — Story 9.3, round 1

Base `074e9df`; reviewed head `2d013e7`.
Sources: `report-verify-9-3-r1.md`, `review-blind-hunter-r1-s9-3.md`,
`review-edge-cases-hunter-r1-s9-3.md`, `review-verification-gap-finder-r1-s9-3.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| T1 | blind | high | `read_build_result_usecase.py:234`: the PR proof (`git fetch` + two `gh` reads) runs inside `hook.stop`, which `hooks.md:14` budgets at 2 s, and can hold the runner's one worker for 120 s. | The Stop hook must do no network: an `in-review` read there returns `None` and writes nothing; the `loop` path proves the PR, writes the result and stops the session. Keep every local read in the hook. |
| T2 | blind | high | `:127`/`:168`: the `story-end` stop is issued only with the first write and never retried; a lost stop leaves a live Dev session that blocks re-dispatch with `CF602`. | When a result already exists at `HEAD` and the Dev session is still live, the loop issues `StopSessionCommand` again (idempotent). Test a lost stop followed by a loop pass. |
| T3 | edge | high | `:106,210`: `_first_seen` is keyed by Story, not attempt/head; after a crash and re-dispatch at a new head, the first `in-review` read is instantly `blocked` and ends a healthy session. | Key the wait by `(story_id, head)`; reset on a head change and when the outcome leaves `in-review`. Test a new head after a previous wait. |
| T4 | gap, verifier | high | AC5's test is not protective: deleting the marker guard at `:260-261` stays green because the fake dedupes by request id and the wake count is unasserted. | The test asserts the wake count and the item count after two passes with a new PR; removing the guard must fail it. |
| T5 | gap | high | AC6's double-writer test never runs the tick, so a second `window-closed` can overwrite `story-end` undetected. | Run the tick after the final-save write and assert the first `end_reason` stands. |
| T6 | edge | medium | A closed PR passes `find_pr`; the PR state is unchecked. | Require `state == OPEN` in the proof. |
| T7 | edge | medium | A failed fetch or `gh` read becomes a false `no PR` and writes `blocked` after the wait. | Distinguish "not proved" from "absent": on a read fault, write nothing and keep waiting; only a successful read with no PR opens the blocked path. |
| T8 | blind | medium | `_keep_evidence` moves files before the verdict and drops the list when no result is written; the later result then carries no evidence. | Remember the moved paths per `(story_id, head)` and include them when the result is written. |
| T9 | blind | medium | `final-save` matches the Dev by agent id, so it can end a different launch with the same id. | Match the registered session id, not the agent id. |
| T10 | edge | medium | A stop that starts between the final-save check and the write loses the stop's reason. | Re-check the stop state at write time; a stop in progress wins. |
| T11 | gap | medium | `build_pr_wait_min` is never read with a non-default value; a hard-coded 15 passes every test. | One test sets `build_pr_wait_min = 2` and proves the wait uses it. |
| T12 | gap | medium | The PR `head_sha` equality is unverified; dropping it passes every test. | A test where the branch holds `HEAD` and the PR names another head writes no result. |
| T13 | gap | low | The plan says `BLOCKED` where the case is `NOT RUN`. | Leader fixes the plan wording; the case and Story record stay `NOT RUN`. |
| T14 | edge | medium | A runner restart loses the wait and can stall. | Accepted (G1): the restart re-reads and waits again; record it with owner 9.13. |
| T15 | edge | medium | A `blocked` head is not rung when its PR appears, against SPEC J19's wording. | Accepted (G2): a blocked build is not reviewable; the DM item names the reason. Record the interpretation. |
| T16 | edge | low | A `setup/` branch PR is not proved by `branch_is_ours` as written. | Story 9.4 owns setup branches; record with that owner. |
| T17 | edge | low | The Validator may have no live session; the wake logs and the result stands. | Story 9.5 owns the health row; record with that owner. |
| T18 | blind | medium | Two of the three `[timeouts]` keys have no reader. | `busy_no_progress_min` is 9.5's; `metric_reading_stale_min` keeps its current constant until a Story reads it. Record with owners. |

## Not fixed in this round

- T14, T15, T16, T17, T18: accepted or owned by another Story.
