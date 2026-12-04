# Triage — Story 9.12, round 3 (final targeted)

Base `67de6ed`; reviewed head `254f261` (docs at `c0bcf49`).
Sources: `report-verify-9-12-r3.md`, `review-blind-hunter-r3-s9-12.md`,
`review-edge-cases-hunter-r3-s9-12.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| R1 | blind F1, edge E1 | high | `review_packet.py:131` re-caps the joined 11-line tail from the end, so `CF304` and the DM `detail` keep only stderr and lose stdout's measured error; the S7 test reads the posted body only. | Drop the second cap; the 4,000 refusal cap bounds the whole. Test 10 stdout + 10 stderr lines through `CF304` and the DM item; stdout's error survives. |
| R2 | blind | medium | The tag list misses `iframe`, `svg`, `object`; only `script` and friends are stripped. | Strip the dangerous/embedded set, keep `<nil>` and `Vec<String>`. Test each. |
| R3 | blind | medium | The 4,000 cap silently drops checks 5–6 of 6 with no marker. | End a cut refusal with `… and N more checks`. Test six checks. |
| R4 | blind | medium | The DM dedupe key includes the SHA but not the refusal state, so a wait-state refusal is reused when the checks change. | Include the refusal detail/check digest in the key; test a wait refusal then a red refusal at one SHA. |
| R5 | blind | medium | The retry-order tests cannot tell `CheckRun.id` order from list order. | One test with the list reversed; the id still picks the newest. |
| R6 | edge E3 | medium | `-_.` folding excuses `a.b` for an npm/Go plan that lists `a-b`. | Fold case and `_`/`-`; keep `.` distinct. Test both. |
| R7 | edge E4 | medium | Superseded reds still raise `staging-failing` and fail lesson evidence; the newest-attempt rule reached the gate only. | Apply the same newest-attempt rule to the staging health and lesson evidence; test an old red + new green. |
| R8 | verifier F1 | low | `pr_grade.py:77` comment says "a second one cannot mask a red gate", now false under `newest_checks`. | Update the comment. |
| R9 | verifier F2 | low | `spec-9-12.md:11,148` still say "drivable". | Correct the wording. |

## Process

Verifier-only confirmation after this batch; no fourth lens set.
