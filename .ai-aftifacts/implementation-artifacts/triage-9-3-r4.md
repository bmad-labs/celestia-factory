# Triage — Story 9.3, round 4 (targeted)

Base `074e9df`; reviewed head `c0fd9e3`.
Sources: `review-edge-cases-hunter-r4-s9-3.md`, `review-blind-hunter-r4-s9-3.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| H1 | edge R4-1 | medium | The wait is wall time (`read_build_result_usecase.py:278`, `build_result.py:112`); a Mac sleep longer than `build_pr_wait_min` makes the first read after wake write `blocked` and end every waiting Dev. AD-12 and `compact_session_usecase.py:59` already use awake time. | Inject `ClockApi` and compare `clock.awake_since(first_seen).total_seconds()` with `wait_min * 60`; wire it in `runner_app.py`. Test a sleep that spans the window: no blocked; the same awake time: blocked. |
| H2 | blind R4-B1 | medium | `_attempt` takes the newest `session.started` for `lab-<n>-dev` and ignores `story_id`; a Lab serves several Stories, so a stale `building` run can key its wait/evidence to another Story's Dev session. | Filter the started records by `story_id` before taking the newest; fall back to `lab_loop` only when no match. Test two Stories' sessions in one Lab log. |
| H3 | blind R4-B2 | medium | The clock starts only after a clean read, so a fault at the first sighting then a clean no-PR read past the window does not block (clock starts at the clean read). | Set the first sighting before the proof read (`setdefault` first), so a fault still starts the clock; a clean read past the window with no PR blocks. Test fault first, clean read later. |
| L1 | blind | low | Wait/evidence entries are never reclaimed when a run leaves `building`. | Drop the Story's entries when the run is not `building` (or when a new attempt appears). Test the map has no stale key after the run moves. |
| L2 | blind | low | The `loop:<n>` fallback can never equal a hook session id. | Accepted: it is only a fallback when no `session.started` exists; record it. |
| L3 | blind | low | A resumed Dev keeps its session id, so it keeps the clock. | Accepted: a resume is the same attempt; the Dev continues its own wait. |
| L4 | edge R4-2 | medium | A chain of crashed attempts shorter than the window never writes a verdict; the reconcile path has no chain budget. | Accepted for this Story (G1): a crash loop is a reconcile/health defect, not the PR wait. Record with the owner `9.5` (health) and `reconcile` follow-up. |

## Note

The review loop stops after this round: H1-H3 are narrow and each names its mechanism. The verifier
confirms them; no fifth lens set.
