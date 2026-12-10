# Story 9.20 round 3: leader handoff to a fresh builder

The last three-lens round found two mediums and three small text/test gaps. The same builder session has run
two fix rounds; hand off to a fresh builder for this final patch. Product code is `7eba9369`; docs `189b888e`.
Branch `feat/epic-9-reliability`.

Reports: `review-blind-hunter-r3-s9-20.md`, `review-edge-cases-r3-s9-20.md`,
`review-verification-gap-r3-s9-20.md`, `report-verify-9-20.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R3-1 | BH M1, EC H1 | A Delivery Manager inbox read fault returns `(None, False)` from `_held`, so `operations_reachable` is false and a DM-owned obligation problem goes to the stalled DM instead of the Operations Director; in the real store the DM append also fails, so the digest never lands (`run_health_digest_usecase.py:391-395`, `:176-178`). | Only the OD fault suppresses the OD route. On the DM fault return `(None, True)`: the DM item may fail, but the OD items must still be built and written. Order the writes so an OD item is appended even when the DM append fails, or catch the DM append and continue. Test: DM inbox unreadable + a DM-owned obligation → one OD item written, no DM obligation item; OD inbox unreadable → one DM item, no OD item; the next good pass writes one. |
| R3-2 | BH M2, EC M1 | `_settles` derives one phrase from the state only; the `validating` row has two owners, so the DM is told to "record the holdout result and move the run on" and the Validator is told to "move the run on" (`sweep_obligations_usecase.py:50`, `:262`). | Make the phrase owner-aware: `validating` + Delivery Manager → "decide the next step after the holdout results"; `validating` + the Lab Validator → "record the holdout result"; other states keep their verb. Test the exact question for both validating owners, a building row and an item row. |
| R3-3 | BH L1 | A notice row settles on its ack, but the question says "record an outcome for the item". | Use the item kind: a `notice`/`health` row says "read and ack the notice"; a work item keeps "record an outcome for the item". Test a `runner:help-escalation:` notice question. |
| R3-4 | BH L2 | The ring's second sentence starts lowercase: "Overdue for X: decide the next step. record an outcome…". | Use the triage's form: `Overdue for <owner>: <summary or settles>; decide the next step`. Test the exact text for a run row and a summary row. |
| R3-5 | VG r3, BH L5 | The replay test runs one loop and does not exercise the `_write_overdue` guard; removing that guard stays green because the store dedupes by request id. | Add a fake store that does **not** dedupe, or clear the index between loops, so the guard is the only barrier; assert one record after two loops and that removing `find_by_request_id` in `_write_overdue` turns it red. Keep the ring-guard wake assertion. |
| R3-6 | BH L4 | On an OD fault, the pass resumes only after the DM acks the item that references the digest. | Accepted limit: the triage chose the DM item so the DM still learns of the problem. Record it in the report; no code change. |
| R3-7 | BH L3 | `SETTLES` in the sweep duplicates `SETTLED_BY` in the rule and has drifted. | No change in this patch: avoiding a refactor at the close. Record it in the report as a known duplication for the next Story. |
| R3-8 | Verifier | The UAT fixture's `depends_on` chain blocks scenarios 2 and 3 after scenario 1 leaves `.4` unmerged. | Leader fixed `tests/uat/run/2026-12-07-01/fixture/factory-plan.yaml`: `.5` and `.6` now have `depends_on: []`. No builder action. |

## After the patch

- Four gates, renders, record checks; paste counts.
- Mutants: R3-1 (restore `(None, False)`), R3-2 (state-only phrase), R3-5 (remove the `_write_overdue` guard)
  must each go red on the named test. Exported copy, removed after.
- Commit on the branch; do not touch `tests/uat/testcases/TC-9.20-01-*.md` or the fixture.
- The verifier re-runs the gates; a round-4 review runs on the small diff with all three lenses. If it passes,
  close the Story and run the UAT.
