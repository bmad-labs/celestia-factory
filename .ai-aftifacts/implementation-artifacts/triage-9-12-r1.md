# Triage — Story 9.12, round 1

Base `67de6ed`; reviewed head `56060a6`.
Sources: `report-verify-9-12-r1.md`, `review-blind-hunter-r1-s9-12.md`,
`review-edge-cases-hunter-r1-s9-12.md`, `review-verification-gap-finder-r1-s9-12.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| T1 | gap | high | AC3's plan→grade wiring is untested: removing `self._planned(story_id)` from `dependency_flags` leaves the suite green while a planned package still grades Silver. | A use-case test with a plan that lists the package (no flag) and one that does not (flag). Deleting the argument must fail it. |
| T2 | edge F2 | medium | `quality_contract.py:274-278`: a failing check with any stderr posts only stderr as the tail, so stdout's real errors vanish. | Tail from `stdout + stderr` (stdout first), capped. Test a check that writes both. |
| T3 | edge F1, blind M1 | medium | A `criterion` result with `target: staging` is accepted, written to `grades/staging-holdouts.jsonl`, then ignored by the readiness read. | Refuse `criterion` unless the target is `story` (`CF101`, field named). Test both targets. |
| T4 | blind M2 | medium | `set_run_state_usecase._blocked` guards only `append`; a DM inbox fault raises before the `CF304` refusal. | Move the lookup and `Record.create` inside the guard. Test a failing inbox read: `CF304` still answers. |
| T5 | blind M3 | medium | The empty-review `CF304` and `NO_SCENARIO` tell a criterion-only Story to run Holdout Scenarios, its one impossible remedy. | Name both remedies ("record the Holdout or criterion result your Story needs"). Test the message. |
| T6 | verifier D3, gap | medium | The `CF304` message tail is uncapped (measured 6,251 chars); only `inbox.item.detail` is capped. | Apply the same named cap to the refusal tail. Test a 64 KB summary at both the refusal and the DM `detail`. |
| T7 | verifier O1, gap | medium | No use-case test for AC1's `reviewing` move passing on `criterion` records. | Add it to `test_set_run_state_usecase.py`. |
| T8 | gap | medium | `TC-9.12-01`'s commands refuse before the gate: no `request_id`, an extra `execute`, and `--json` is not a field. | Case owner fixes the commands; no code change. |
| T9 | verifier D1 | low | The record says 6,164; the head measures 6,166. | Update the count. |
| T10 | verifier D5 | low | Deferred owners are dispositions, not named owners. | Name an owner each. |
| T11 | gap | low | The DM dedupe key can drop the SHA. | Include the SHA/head in the key; test two heads. |
| T12 | edge | low | A check summary with HTML reaches the prompt/inbox unescaped. | Strip or escape at the read; test one. |
| T13 | blind | low | Scenario and criterion ids share one result map and can mask each other. | Key separately or prefix; test. |
| T14 | edge F3 | medium | A Story that has Scenarios can pass `CF304` on a criterion record; the packet cannot know the planned set (the 5.6 gap). | Accepted for this Story; record with the 5.6 owner. |

## Design

Clause 18 (landing): `shared-domain.md:49` says every added dependency flags; it must state RD-8's planned-list rule.
