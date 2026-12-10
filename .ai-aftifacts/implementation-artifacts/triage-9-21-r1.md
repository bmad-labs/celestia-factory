# Story 9.21 round 1: leader triage

Base: `27155907`. Reports: `review-9-21-blind-r1.md`, `review-9-21-edge-r1.md`, `review-9-21-gap-r1.md`,
`report-9-21-verify.md` (pending).

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| A1 | blind H1 | The `plan:` row opens at the **newest** PO `session.started` (`obligations.py:484`); every resume moves the deadline, so a PO that restarts faster than `plan_wait_min` is never rung. | Open the row at the **oldest** `session.started` in the current log — the Factory start the AC names ("since the start"). A PO restart must not move it. Tests: two starts → the earlier opens the row; a restart after the deadline still rings. |
| A2 | blind H2, edge H | `reconcile_runs_usecase.py:108-115` receives the new `refused` answer and `continue`s, so after a runner restart a refused claim never parks and never rings (AC 2). | Park on `refused` in the reconcile path too, through the same `_park` key. Test: a reconcile pass with a refused answer writes one park and one DM ring. |
| A3 | blind H3, edge M | `register_session_start_usecase.py:100` clears `last_outcome_at` on a resume, so an item settled by `pr open` reopens and rings at once (AC 6 "no false ring"). | Keep the previous outcome mark across a resume; only a new turn clears it. Tests: resume then no new answer → no ring; a new answer after resume → settles. |
| A4 | blind H4 | The park appends (`set_run_state_usecase.py:251,263`) are unguarded: a store fault after the claim record loses the park while the holder's Dev still holds the Lab. | Guard them; on failure log and leave the run claimed so the next reconcile retries (A2 makes the retry park). Test with a store that fails once. |
| A5 | blind M2 | The AC 3 test lost the blocked-reason assertion. | Restore it. |
| A6 | blind M3 | The replay test never reaches the park guards. | Arrange a refusal that reaches them; keep the replay assertion. |
| A7 | blind M4 | The refresh error is swallowed; no test covers a claim right after a merge. | Log the refresh failure; add the claim-after-merge test. |
| A8 | blind M5 | The plan settle misses the PO's `new-epic` decision subject and duplicates canonical literals. | Read the subjects the PO skill actually writes (`split`, and the new-epic subject if the skill names it); one constant, no duplicate literals. Test each. |
| A9 | blind M6 | `test_turn_outcome.py:72` builds `deadline=None`. | Fix the fixture to a real deadline. |
| A10 | gap H | No test tells `DispatchHeld` from `FactoryError`; reverting keeps 175 green, so AC 2's park can die silently. | Assert the raised type in the dispatch test. |
| A11 | gap M | The replay branch never asserts the plan-tree refresh; `decisions` always-read unverified; newest-session and `since` have no negative case; the sweep wiring has no test; the plan settle text is unpinned. | Add the five tests named in `review-9-21-gap-r1.md`. |

## Not fixed, with the reason

- **blind M1** a git read fault counts as "plan present", so the row stays silent while the fault lasts: this is the
  approved spec decision (a fault never rings the PO) and it logs; recorded, not changed.

## After the fixes

Four gates with counts, the verifier re-runs gates and the ten mutants, then three fresh reviewers read
`27155907...<new head>`.
