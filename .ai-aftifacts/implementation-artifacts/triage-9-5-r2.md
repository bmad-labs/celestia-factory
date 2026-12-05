# Triage — Story 9.5, round 2 (final targeted)

Base `c1b09141`; reviewed head `90d8138d`.
Sources: `report-verify-9-5-r2.md`, `review-blind-hunter-r2-s9-5.md`,
`review-edge-cases-hunter-r2-s9-5.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| Z1 | blind H1, verifier F1, edge E1 | medium | `run_health_digest_usecase.py:145` computes `new` over the carried list plus the Agent rows, so a non-due pass re-items an acked scheduled problem and wakes the DM. | Use the gated set for `new`; a non-due pass re-checks only the rows it can see. Test a second new Agent row with an acked scheduled row. |
| Z2 | edge E2 | medium | The PO's help-request review ask routes to the DM (`help_ladder.py:48`), while the text promises the Review Lead. | Route the PO's ask to the Review Lead (or change the ladder for this request); test the addressee. |
| Z3 | edge E3 | medium | The Review Lead may answer with `SendMessage`, leaving the help open; the 5-minute move-up ends in a User Escalation. | The skill says answer with `help-request reply`; a text test pins it. |
| Z4 | blind M1 | medium | Both new rows ignore liveness: a drowned registry entry reports `blocked-session`/`hung-session` forever. | Skip a row whose session is not live in the registry, or name it once and stop. Test a stale entry. |
| Z5 | blind, verifier | medium | AC2/AC6 tests use a due digest, so the scheduled-only path is not exercised. | One non-due test each. |
| Z6 | blind, edge E5 | low | "Oldest child command" is the first PID from `ps`, not the oldest by start time. | Pick by start time where `ps` gives it; test two children. |
| Z7 | blind | low | The DM skill omits both new check names, so AC6's notice has no instruction. | Name them in the skill. |
| Z8 | edge E4 | low | The PO asks the DM for a merge the DM already owns; the PO cannot see the verdict. | Accepted: the DM owns the merge; the PO's review ask is Z2. |

## Note

No high remains; verifier-only confirmation follows this batch.
