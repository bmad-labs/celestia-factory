# UAT run 2026-12-30-05

VM `factory-lab`, branch `feat/11-3-factory-prs-merge`, Story 11.3 at `1f0d03f0`. GitHub is the stand-in.

| Case | Result |
| --- | --- |
| TC-11.3-01 | FAIL: a wrong case text. Rerun in `2026-12-30-06` |
| TC-9.30-01 | PASS |
| TC-pq-03 | PASS |
| TC-11.1-01 | PASS |
| TC-11.2-01 | PASS |

`TC-11.3-01` expected no label on the free PR 71. It holds `Factory Enhancement`, the category label that the spine gives each `proposal/` PR ("PR category label"). Each other check of the case matched. The case text is fixed; the product is not changed.

What the run showed, read from the scratch origin and from the state of the stand-in:

| Step | Observed | Evidence |
| --- | --- | --- |
| No switch key; a free Proposal (71) after the approve | on `main`; no `Manual`, no assignee | `evidence/tc-11301-config.txt`, `evidence/tc-11301-free.txt` |
| Eight PRs with a kept path (72 to 79) | `Manual`; `CF401` with the label, `CF202` with the path when the label is off; `main` did not move | `evidence/tc-11301-marks.txt`, `evidence/tc-11301-kept.txt`, `evidence/tc-11301-paths.txt` |
| `director_merges_proposals = false` | `CF401` names the switch | `evidence/tc-11301-off.txt` |
| A Proposal that changes `quality.toml` (TC-9.30-01) | `CF401`, then `CF202` | `evidence/tc-9301-refusals.txt` |
| A Proposal whose runtime does not load | `CF999` names the module | `evidence/tc-9301-refusals.txt` |
| Switch off, five open PRs (TC-pq-03) | `Manual` one time on the User's three PRs only | `evidence/tc-pq03-labels.txt`, `evidence/tc-pq03-writes.txt` |
| Grades of Blueprint Change PRs with the switch off (TC-11.1-01) | gold merges; silver and bronze wait; a Bronze PR with a workflow file waits also at `bronze_approver = "factory"` | `evidence/tc-1111-marks.txt`, `evidence/tc-1111-marks-factory.txt` |
| Blueprint reviews (TC-11.2-01) | no merge without a review at the head; one comment, one picture | `evidence/tc-1121-refusals.txt`, `evidence/tc-1121-head.txt`, `evidence/tc-1121-issue.txt` |
