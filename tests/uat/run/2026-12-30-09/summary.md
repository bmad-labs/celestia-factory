# UAT run 2026-12-30-09

VM `factory-lab`, branch `feat/11-5-work-of-the-same-kind-shares-one-pr`, Story 11.5 at `45c4ef6e`. GitHub is the stand-in and the origin is a local folder.

| Case | Result |
| --- | --- |
| TC-11.5-01 | PASS |
| TC-11.1-01 | PASS |
| TC-11.2-01 | PASS |
| TC-11.3-01 | PASS |
| TC-9.30-01 | PASS |
| TC-7.7-01 | PASS |
| TC-pq-03 | PASS |
| TC-11.5-03 | NOT RUN: the setup of the case was wrong. No assertion ran. See run `2026-12-30-11` |

| Step | Observed | Evidence |
| --- | --- | --- |
| The deploy after the merge of PR 71 in `TC-11.3-01` | one deploy at 14:17:35; the eight path requests and the switch request came from 14:17:39 to 14:17:41 and got the expected codes | `evidence/runner.log.20261230T141805Z.prev`, `evidence/tc-11301-paths.txt`, `evidence/tc-11301-off.txt` |
| `TC-11.5-03`, first setup fault | the PO started before the runner deployed the changed `config/`, so the runner restarted it at 14:34:05 and the scratch `claude` could not bring it back | `evidence/runner.log` |
| `TC-11.5-03`, second setup fault | the runner rejected the hand-written `grades/readiness.jsonl` at 14:34:04, because its journal did not name the file | `evidence/runner.log` |

Cut: the home path of the guest account is `~`. No transcript is here.
