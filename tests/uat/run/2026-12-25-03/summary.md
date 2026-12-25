# UAT run 2026-12-25-03 — the User sets who approves a grade

**Cases**: TC-ap-01 PASS. TC-rc-01 FAIL (test data).
**Environment**: the VM `factory-lab`, booted headless; the harness `tests/uat/harness/story-3-7/` with its stand-in GitHub and the
real runner. No real GitHub and no Claude Code turn. The VM is off again and the scratch home is removed.

| Check | Observed | Evidence |
| --- | --- | --- |
| The Silver PR waits, with one question | the grade outcome ends with "it waits for the approval of the User"; one question comment | `evidence/tc-ap01-grade.json`, `evidence/tc-ap01-asked.txt` |
| `silver_approver = "factory"` ends the question | the Escalation closed within one loop; the Delivery Manager has one notice | `evidence/tc-ap01-escalations.jsonl`, `evidence/tc-ap01-inbox.jsonl` |
| Back at `user` | the merge is refused `CF401`; the new grade request asks again | `evidence/tc-ap01-merge.json`, `evidence/tc-ap01-grade-2.json`, `evidence/tc-ap01-opened.txt` |

TC-rc-01 graded Bronze: the seeded PR changed `sprint-status.yaml`, which a Story PR may not change. The case is
corrected; see run `2026-12-25-04`.
