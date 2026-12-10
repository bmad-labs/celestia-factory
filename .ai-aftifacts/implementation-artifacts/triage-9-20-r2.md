# Story 9.20 round 2: leader triage

Base for the fix: `fa2b561f` (docs head `e1ea50a4`). Reports: `review-blind-hunter-r2-s9-20.md`,
`review-edge-cases-r2-s9-20.md`, `review-verification-gap-r2-s9-20.md`, `report-verify-9-20.md`.

This is the last fix round. Fix every row below; a false-pass test is a defect. Do not add scope.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R2-1 | BH H1, EC M1 | The push record reads `refs/heads/<branch>`, but the push sends `HEAD:refs/heads/<branch>` and never moves the local branch ref (`push_own_branch_usecase.py:56`; `git_cli_api.py:198`). | Read `ref_sha(worktree, "HEAD")`, the commit the refspec sends. Change the test to expect the HEAD sha; keep the `HEAD`-differs-from-branch case and assert the pushed commit. A `run.build-result` names HEAD (`read_build_result_usecase.py:204`), so this is the only value that can settle the row. |
| R2-2 | EC H1, BH L1 | `_runner_reminder` also skips every runner `notice`, so real notices (`runner:help-escalation:`, board, restart, stop) open no row, contradicting AC 1 and `obligations.md:19`. | Delete the third condition; keep the two prefix checks (`OBLIGATION_KEY`, `runner:health-item:`). Test: a `runner:help-escalation:<id>` notice opens one row; a prefixed ring item opens none. |
| R2-3 | BH M1 | The escalation question and health detail read as broken English: "…for X to a run.build-result at its sha… for 1-2". | Keep `settled_by` for the ledger; give `_settles` a verb phrase ("wait until the runner reads a build result at its sha") and do not append `for <story>` inside a clause that already names it. Test the exact question for a building row and an item row. |
| R2-4 | BH L5, EC L1 | A state log with a result but no move opens a row (the result check is after the no-move branch), and a push with no state log opens an unsettleable row. | Move the result check before the move branch. When the log or a move is missing: log one warning and open no row (no fallback owner). Update the R1-15 tests: no row, one warning, for both the missing log and the result-only log. |
| R2-5 | EC M2, BH L2, VG | The naive-time test cannot fail, and `_moment`'s UTC coercion has no why comment. | Keep the coercion (every writer stamps an offset). Add the comment. Make the test assert the naive row's fate: with the clock's real subtraction, the naive row is coerced to UTC and ringed at that time (or skipped); the mutant that removes the coercion goes red. |
| R2-6 | BH L9 | `request_key` promises ≤128 but a long suffix can exceed it. | Hash the suffix as well, or truncate the whole id with a 32-hex digest; assert `len(id) <= 128` inside the helper and add a long-suffix test. |
| R2-7 | BH L10 | An unreadable OD inbox makes every DM-owned problem "new", so each digest adds one more OD item. | When the OD inbox is unreadable: still write the DM item, skip the OD items for that pass, and log once. Test: a broken OD inbox writes one DM item and no OD item; the next good pass writes one. |
| R2-8 | BH L3 | A 200-char item summary makes the ring text drop the owner and the action. | Build the ring text owner-first: `Overdue for <owner display name>: <summary or ref>; decide the next step`. Test a 200-char summary still names the owner and the action. |
| R2-9 | BH L4, EC L5 | `Obligation.ref` is written and never read. | Delete the field and its assignment; the ring uses `summary`. |
| R2-10 | BH L6 | The display-name read runs outside the per-row guard and re-reads the registry per action. | Read the sessions once in `execute` (it already has the tuple) into a `{agent_id: name}` map; pass it to the actions and health detail. One registry fault must not abort the sweep after its actions. |
| R2-11 | BH L13, VG R1-7 | The replay test deletes the record it should find, and the guard removal stays green; the wake effect is unasserted. | Keep the record; assert the appended count on both loops and exactly one wake per row. Add a mutant that removes the `find_by_request_id` guard before the wake; the new assert goes red. If the store dedupes the item, the wake assert still proves the guard. |
| R2-12 | VG R1-26 | The claimed deadline test asserts only equality across records; `_action_deadline → row.opened_at` passes. | Assert the first record's `deadline == clock.now()` and the escalation record reuses that exact value. |
| R2-13 | BH L7 | The retry test never asserts the reused Escalation request id. | Assert `commands[0].request_id == commands[1].request_id`. |
| R2-14 | BH L2 | The `_moment` coercion has no why comment. | Folded into R2-5. |
| R2-15 | BH L14 | The shared-agent building test passes at the earlier filter. | Keep it: it proves the filter. With R2-4 removing the fallback, its name stays true. No change. |
| R2-16 | BH L8 | The TTL skip can leave an obligation problem silent forever if the sweep stops. | Deferred: the lifetime of an obligation problem needs a design decision (keep forever vs a longer TTL vs a sweep-liveness log). Add to `deferred-work.md` with the blocker. |
| R2-17 | BH L11 | A `done` spec answers `dispatched=False`, which the handler counts as a refusal. | Accepted, not fixed: a `done` spec on a `claimed` run is a stale run only the DM can reconcile; the third refusal rings the DM, which is the signal. Record the reason in the fix report. |
| R2-18 | BH L12 | `>=` settles on an outcome written before the ack in the same millisecond. | Accepted: same-millisecond means the owner acted in the same instant; settling is the safe reading. Record the reason. |

## After the fixes

- Re-run the four gates, the renders and the record checks; paste counts.
- Re-run R2-1, R2-2, R2-4, R2-11 as mutants; every one must go red on the named test.
- The same verifier re-runs the gates and the UAT case check.
- A round-3 review runs on `fa2b561f...<fix head>` with all three lenses; the diff must stay small.
- The verifier patches TC-9.20-01 scenario 1 to copy the DM ring notice to evidence (its own follow-up).
