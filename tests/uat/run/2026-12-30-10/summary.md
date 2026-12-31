# UAT run 2026-12-30-10

VM `factory-lab`, branch `feat/11-5-work-of-the-same-kind-shares-one-pr`, Story 11.5 at `45c4ef6e`.

| Case | Result |
| --- | --- |
| TC-11.5-03 | NOT RUN: the corrected setup was still wrong. No assertion ran. See run `2026-12-30-11` |

The case waited for the deploy, and it did its job: no restart. But the case added the path of the grade to `write-journal.txt` while the runner was up. The runner reads that file only at its start, so it rejected the grade again at 14:44:33 (`evidence/runner.log`). The verifier stopped the PO session before it made a plan.

Cut: the home path of the guest account is `~`. No transcript is here.
