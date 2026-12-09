# Story 9.28 round 1: leader triage

Base: `63fe6f9d`. Reports: `report-9-28-verify.md` (pending), `review-9-28-blind-r1.md`,
`review-9-28-edge-r1.md`, `review-9-28-gap-r1.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| Z1 | blind H1, edge M2 | A User pause set during the login pause stores the login reason (`control.py:63`, `pause_factory_usecase.py:68`), so the next logged-in tick resumes the **User's** pause (`sum_meters_usecase.py:402`). | Make the pause reasons a set with a precedence (User > login > rate limit), or keep a separate User pause flag. The login release removes only the login reason and resumes only when no other reason remains. Tests: User pause during the login pause survives a login recovery; a login recovery with no other reason resumes. |
| Z2 | blind M1, edge M1 | After a manual resume or a foreign pause release, the login recovery never removes the `claude-login` problem nor closes the Escalation (`sum_meters_usecase.py:365`); a test pins the gap (`test_sum_meters_usecase.py:716`). | On every tick where the auth reads logged in and the `claude-login` problem or Escalation exists, remove it and close the Escalation, whatever ended the pause. Update that test. |
| Z3 | blind M2 | A login failure during a User pause sends `PauseFactoryCommand` on every failed turn. | Send the pause only when the login reason is not already present; count/one Escalation per outage (already keyed). Test. |
| Z4 | blind M5 | The login release resumes while `budget.json` still holds a plan wait. | Resume only when no other reason remains (the same set as Z1), including the plan and budget waits. Test. |
| Z5 | blind M6 | The "Leave the Factory paused" option is inert: the next tick resumes anyway. | Make it real: choosing it writes a User pause (so the Factory stays paused until the User resumes). Test that the tick does not resume after that choice. |
| Z6 | blind M3 | The one-Escalation test cannot fail: `FakeHealth.add` moves `since` and `NOW` is frozen, so a clock-keyed mutant passes. | Make the fake keep `since`, or pin the key directly; show the mutant now dies. |
| Z7 | blind M4 | `SumMetersUseCase` imports `help`'s use case (module-boundary breach) and takes 11 parameters. | Replace the direct import with the existing command path on the bus (or report that a design row is needed and stop). Do not add an 11th-or-later parameter: if the constructor grows, bundle the pause collaborators. |
| Z8 | gap F1–F6, blind M3 | Literals, key, close/remove failure, `CF104` retry, handler precedence unpinned; a frozen clock hides the key. | Pin each: the scope and reason literals, the outage key, the close/remove failure branch ("resume anyway" with a log), the `CF104` retry, the handler's outage-start precedence. |

## Not fixed, with the reason

- Nothing rejected yet; the verifier's rows arrive in the same session and are added to this batch.

## After the fixes

Four gates with counts, verifier re-runs gates and mutants, three fresh reviewers read `63fe6f9d...<new head>`.
