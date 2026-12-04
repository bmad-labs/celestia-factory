# Triage — Story 9.3, round 3

Base `074e9df`; reviewed head `079ffba`.
Sources: `report-verify-9-3-r3.md`, `review-edge-cases-hunter-r3-s9-3.md`,
`review-verification-gap-finder-r3-s9-3.md`. The Blind lens was interrupted by a server restart and
produced no report.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| G1 | edge R3-1 | high | `read_build_result_usecase.py:246`: the wait is keyed by `lab_loop`, which counts send-back moves, not dispatches. A reconcile re-dispatch writes no `run.state-changed`, so a new Dev at the same `HEAD` inherits the dead attempt's `first_seen` and is `blocked` after the window. F1's test fabricates a `lab_loop` no writer produces on that path. | Key the wait and the evidence by the Dev session that owns the attempt. The hook has its `session_id`; the loop reads the latest `session.started` for `f"{lab_id}-dev"` from that Agent's `sessions` log (`record_source("sessions", agent_id=...)`). Test a re-dispatch at the same head with a new session id: it waits its own window. |
| G2 | edge R3-2 | medium | F3 resets the clock on a proof fault, so a persistent `gh` failure never expires the wait and the Story hangs. | A fault gives no verdict and leaves the clock running. A later successful read with no PR after the window writes `blocked`; a fault never writes one. Test a fault across the window, then a clean read with no PR. |
| G3 | gap | medium | `read_build_result_usecase.py:209-211`: the new wait reset (`_forget_wait`) has no test; deleting it leaves 55 tests green. | Add the test: an `in-review` read with no PR starts the wait, a later read with the spec back at `in-progress` clears it, and a new `in-review` waits a full window. |
| G4 | gap, verifier | low | The Story record's gate table says 6065 and names `e638799`; the final head is `079ffba`/`e6d26d5` with 6071 passed. | Update the head and the counts. |
| G5 | gap | low | F8 (a wrong branch is blamed on the PR) has no owner row. | Record it as deferred with the owner `9.4` (branch rules) or a follow-up. |
| G6 | gap | low | F9 is described as pending, while `079ffba` applies clause C10. | Mark F9 applied by C10. |
| G7 | gap | low | The test module header still describes the old loop behaviour. | Update the docstring. |
| G8 | gap | low | AGENTS `:239`/`:242` calls a missing-harness case `BLOCKED`; the court case is `NOT RUN`. | Record the interpretation in the Story: a court on `factory-lab` is drivable, only unscheduled; `BLOCKED` stays for a case the agent cannot drive (battery, sleep, a TCC prompt). |

## Accepted

- E6 branch rename mid-await: a rename is the Dev's own action; the next read waits or blocks as the facts say.
- E9 dict growth: entries are cleared on write and on leaving `in-review`; a long run holds at most one entry per live attempt.
