# Story 9.15 round 1: leader triage

Base `0c336f02`. Reports: `review-blind-hunter-r1-s9-15.md`, `review-edge-cases-r1-s9-15.md`,
`review-verification-gap-r1-s9-15.md`, `report-verify-9-15.md`.

| # | Source | Finding | Fix |
| --- | --- | --- | --- |
| R1-15-1 | BH top, EC M1 | The announce loop scans only `validating`; a DM park/review move loses the Setup PR forever. A Review Cycle send-back with a no-op push repeats `runner:building:<story>:<head>` with new counters, the store refuses `CF104`, the run stays `building`, and the DM is never rung. | Announce any setup Story whose validation passed at the `validated_sha` and whose Setup PR is open, whatever the run state is now (reviewing/parked/claimed), once. Key the building move by the head **and** the review cycle (or skip it when the run is no longer `claimed`); a send-back no-op must still produce the result and ring the DM. Test both. |
| R1-15-2 | EC M2 | The claimed head takes any push of the Story, not the Story's own branch, so a building row opens for a head no PR carries and the result is a false `blocked`. | Match the push branch to the Story's own branch (`story/<id>-…` or the recorded `setup/` branch). Test a push of another branch with the same story id. |
| R1-15-3 | EC M3 | A registry Dev entry with `story_id=None` counts as this Story's live Dev and stops `lab-1-dev` on another Story. | The claimed read's live Dev must be the Story's Dev: `story_id == story`, or its worktree is the Story's; `None` is not this Story. Test the other-Story Dev. |
| R1-15-4 | EC lows | A draft or non-`main` Setup PR is announced "ready to merge"; a closed/merged Setup PR is retried forever. | Announce only an open, non-draft PR whose base is `main`; stop retrying a closed/merged PR. Test both. |
| R1-15-5 | BH | The Stop hook reads the whole factory `pushes.jsonl` on every Dev turn, even for a `building` run. | Read only the Story's own push records (the log/record for the Story). Test the read scope. |
| R1-15-6 | BH | The runner's `building` move takes no `cost.reading` (`modules.md:203`). | Add the cost reading like the other moves, or record the deviation with the design citation. Prefer the reading if the module row expects it. |
| R1-15-7 | VG medium | The `find_pr(branch)` lookup is unpinned: a fake ignores the branch; `find_pr(story_id)` and dropping the sha match stay green. | Test the branch argument and a push at another sha. |
| R1-15-8 | VG medium | The `validation_passed` state guard has no failing test. | Test the wrong state. |
| R1-15-9 | VG low | The comment body's "Ready for you to merge" clause is unasserted. | Assert the body. |
| R1-15-10 | BH lows | Partial-validation false pass; no `setup_ready` controller test; no assign-failure test; key idempotency untested; no git-HEAD-ahead fixture; wasted `_head` per tick; dead `now`/`RUN_STATE`; stale docstrings; infinite `gh` polling after merge. | Fix the cheap ones: the partial-validation test, the controller test, the assign failure, the key idempotency, the `_head` reuse, the docstrings, the poll stop. |

After: four gates; mutants for R1-15-1, R1-15-2, R1-15-3, R1-15-4; commit; verifier re-run; a new lens round.
