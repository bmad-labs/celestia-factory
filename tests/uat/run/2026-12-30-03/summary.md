# UAT run 2026-12-30-03 — a grade and a setting for each Blueprint change

**Case**: TC-11.1-01 PASS.
**Environment**: the VM `factory-lab`, booted headless; the harness `tests/uat/harness/story-3-7/` with its stand-in GitHub and the
real runner. No real GitHub and no Claude Code turn. The VM is off again and the scratch home is removed.

| Check | Observed | Evidence |
| --- | --- | --- |
| One grade per PR, no Bronze key in the config | `81` gold, `82` silver, `83` bronze, `84` gold; only 82 and 83 hold `Manual` and the User | `evidence/tc-1111-marks.txt`, `evidence/tc-1111-config.txt` |
| Silver waits, Gold merges, the Proposal switch is off | 82 `CF401` naming `silver_approver`; `main` is the head of 81 | `evidence/tc-1111-outcomes-1.txt`, `evidence/tc-1111-merge.txt` |
| A new commit with an intent file on the Gold PR 84 | `bronze`, `Manual` and the User | `evidence/tc-1111-marks-84.txt` |
| `bronze_approver = "factory"`, `Manual` removed from 83 | no `Manual` again, and the User's assignment ended; 84 keeps both |
| A Bronze PR 85 that also changes a workflow, with `bronze_approver = "factory"` | `bronze`, `Manual` and the User | `evidence/tc-1111-marks-factory.txt` | `evidence/tc-1111-marks-factory.txt` |
| The Bronze PR 83 with a red, then a green check | `CF304` and no merge, then `main` is the head of 83 | `evidence/tc-1111-outcomes-2.txt`, `evidence/tc-1111-bronze.txt` |
