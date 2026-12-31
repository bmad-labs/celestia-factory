# UAT run 2026-12-30-04

VM `factory-lab`, branch `feat/blueprint-pr-grades`, Story 11.2 on top of `522312f8`, not committed at the time of the run. GitHub is the stand-in.

| Case | Result |
| --- | --- |
| TC-11.2-01 | PASS |
| TC-11.1-01 | PASS |
| TC-9.30-01 | PASS |
| TC-pq-03 | PASS |

What TC-11.2-01 showed, read from the scratch origin and from the state of the stand-in:

| Step | Observed | Evidence |
| --- | --- | --- |
| Merge of PR 91 with no review | `CF304` names the command, PR 91 and the SHA; `main` did not move | `evidence/tc-1121-refusals.txt` |
| Review by the Delivery Manager; a review that mentions the User | `CF201`; `CF101` with the field `after`; no review file | `evidence/tc-1121-role.json`, `evidence/tc-1121-mention.json` |
| The same review two times, then other input | one comment, one picture, one link; `CF104` | `evidence/tc-1121-comments.txt`, `evidence/tc-1121-review-*.json` |
| A conflict in a design PR | `bronze` and `Manual`; the comment names the conflict | `evidence/tc-1121-labels-94.txt` |
| A new commit after the review | `CF304` until the new head has a review, then the PR merges | `evidence/tc-1121-head.txt` |
| Merges by the Factory (91) and by the User (92 with a review, 93 with none) | one issue, three rows, two closed blocks with a picture | `evidence/tc-1121-issue.txt` |

Not covered: the drawing of the picture on GitHub, and the grade of a Story PR with a design file (`test_execute_request_usecase.py` holds it).
