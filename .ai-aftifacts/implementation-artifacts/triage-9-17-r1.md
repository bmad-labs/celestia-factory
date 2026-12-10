# Story 9.17 round 1: leader triage

Base `13325e9e`. Reports: `review-blind-hunter-r1-s9-17.md`, `review-edge-cases-r1-s9-17.md`,
`review-verification-gap-r1-s9-17.md`, `report-verify-9-17.md`.

| # | Source | Finding | Fix |
| --- | --- | --- | --- |
| R1-17-1 | EC M, BH M2 | The supersede close runs before the ask; a refused ask makes the retry open a second issue; a superseded Silver issue never closes (R22 survives; the merge test seeds both on one issue). | Ask first (comment on the same issue), then close the earlier record as `superseded`; a refused ask retries without a second issue. Test a refused ask and the merge close. |
| R1-17-2 | EC M, BH M3 | `_close_silver_escalations` skips superseded records, so legacy #84/#89 issues stay open after the merge. | Close every not-closed Silver Escalation of the PR on merge/close, superseded included; test the legacy pair. |
| R1-17-3 | EC M | The runner closes an Agent-owned Silver Escalation (no opener filter). | Close only the runner's own Silver Escalations; leave an Agent's to its opener; test. |
| R1-17-4 | EC M | A User-closed issue never ends the watch. | Watch until the issue is closed by anyone; test a User close. |
| R1-17-5 | EC M, BH M6 | A plan `dependencies` entry with a version still raises false Silver; `_package_name` is name-only; `ruff==0.17.3` still flags. | Normalise the planned package name (strip the version/specifier) on both sides; test `ruff==0.17.3` planned and unplanned. |
| R1-17-6 | EC M | A re-grade at a superseded SHA reuses the closed record and loses the question. | Open a new record on the same issue for the new SHA; test. |
| R1-17-7 | VG, BH M1 | The named `test_should_open_no_new_issue_when_the_command_names_an_issue` and `..._comment_the_question_once...` do not exist; the `risk_flags` `(flag,path,subject)` key, the `open_silver_escalations` kind filter, and `from_params`'s `issue` are unpinned. | Add the tests; make the named ones exist. |
| R1-17-8 | BH M5/M7 | The recommendation calls runtime deps "the dev tool you agreed"; the PO skill says "as each manifest names them" while `_package_name` is name-only; the applied design proposal still reads "Proposed — not applied". | Fix the recommendation wording; align the PO skill; set the proposal status to applied (detail). |
| R1-17-9 | BH lows | Duplicate package/recommendation; an edited answer never reaches an Agent; `grade.pr` under-reports flags; the loader test; `..` in three skills; the false no-cache warning at `0`; the PR-state sentence; the nested `node_modules` licence; "not in the lock file" on `uv.lock`; the unfalsifiable health assert; the dead `RECOMMENDATIONS` entry; the test name; the docstring. | Fix the cheap ones; record the rest. |

After: four gates; mutants for R1-17-1, R1-17-2, R1-17-5, R1-17-6; commit; verifier re-run; a new lens round.
