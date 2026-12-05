# Triage — Story 9.5, round 1

Base `c1b09141`; reviewed head `8bd64c25`.
Sources: `report-verify-9-5-r1.md`, `review-blind-hunter-r1-s9-5.md`,
`review-edge-cases-hunter-r1-s9-5.md`, `review-verification-gap-finder-r1-s9-5.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| W1 | blind H1 | high | `health_digest.py:121` checks `SessionStatus.WAITING`, but `session_health.py:55` maps Claude's `waiting` to `BLOCKED` before the registry write, so AC6's row is unreachable; the test constructs `WAITING` directly. | Check `BLOCKED` (keep `WAITING` for old registries); test the real status mapping. |
| W2 | blind H2, edge E1, verifier F2 | high | An early `health.digest` becomes `last_digest`, so `digest_due` measures from it; one new row moves the 15-minute clock and can delay the scheduled checks. Acked/healed rows re-item on non-due passes. | Keep the 15-minute clock on the last **scheduled** digest, not any early write; a healed/acked row is re-checked before re-iteming. Tests. |
| W3 | blind H3 | high | The PO waits on a `verdict` item only the DM receives, so its review ask dead-ends. | The PO asks the Review Lead with a `help` (or `message`) item; the Review Lead answers the PO; the verdict still goes to the DM. Skill text + test. |
| W4 | gap H1 | high | AC6's "notice to the User" is untested: the test asserts the rule tuple only; filtering waiting rows from `_agent_rows` stays green. | Use-case test: a blocked session seeds one row and one DM `health` item; filtering it fails. |
| W5 | gap H2, verifier F1 | high | AC2's help wiring at `run_health_digest_usecase.py:219` is untested; passing `()` stays green. | A use-case test with a real absent recipient; removing the call fails. |
| W6 | edge E4 | medium | No-progress counts a Mac sleep as elapsed busy time (measured 490 min). | Use awake time (`ClockApi.awake_since`); test a logged sleep. |
| W7 | edge E5 | medium | A relaunched session is blamed after 10 minutes despite `started_at = now`. | Measure the progress window from the session's own start; test a fresh relaunch. |
| W8 | edge E7 | medium | A second help request to the same gone helper is deduped away. | Include the request identity/time in the key; test two requests. |
| W9 | gap | medium | AC3's oldest child is tested with one child; the item-vs-growth clock is unproven. | Two children, the oldest named; the clock from the oldest item. |
| W10 | gap | medium | AC4's skill text reads "Fix Stories first", not "The Plan PR"; the UAT case has a wrong `jq` and an impossible Given; the harness gate overclaims. | Fix the skill/test text and the UAT case (case owner); correct the gate. |
| W11 | verifier F3/F4 | low | The `_add_lab_contacts` docstring claims a retry heals; `lab_lists` has three dead params. | Correct/remove. |

## Note

W1-W5 are highs; W2 is the digest starvation the court would hit next.
