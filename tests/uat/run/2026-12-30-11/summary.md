# UAT run 2026-12-30-11

VM `factory-lab`, branch `feat/11-5-work-of-the-same-kind-shares-one-pr`, Story 11.5 at `45c4ef6e`. GitHub is the stand-in and the origin is a local folder. All three cases run real Claude Code 2.1.308 sessions.

| Case | Result |
| --- | --- |
| TC-11.5-02 | PASS |
| TC-11.5-03 | PASS (with the corrected setup) |
| TC-11.5-04 | PASS |

| Step | Observed | Evidence |
| --- | --- | --- |
| Two changes of one day | one PR `proposal/2026-12-30` with two commits; the second change has its evidence in a comment of that PR | `evidence/tc-11502-facts.txt`, `evidence/tc-11502-day.txt`, `evidence/tc-11502-gh-state.json` |
| A change for the User | its own PR `proposal/user-coverage-85`, only `quality.toml` | `evidence/tc-11502-branches.txt`, `evidence/tc-11502-gh-state.json` |
| A repair | its own PR `proposal/repair-dev-skill-command`, only the faulty line | the same files |
| Five failed setup checks | the PO read the grade; one unit, one `setup` Story with a file for each of the five checks; both feature Stories wait for it | `evidence/tc-11503-facts.txt`, `evidence/tc-11503-plan.yaml`, `evidence/tc-11503-transcript-cut.txt` |
| `undo #71 change 2` | one PR `proposal/repair-undo-finding-file` that reverts `7fc3a66`; change 1 stays | `evidence/tc-11504-facts.txt`, `evidence/tc-11504-transcript-cut.txt` |

In `TC-11.5-04` the Operations Director read the comment in its inbox in its boot turn and opened the PR at 15:03:45. The typed line of the case came at 15:04:36, when the work was done.

Cut: the home path of the guest account is `~`. `tc-1150*-transcript-cut.txt` holds only the User's lines and the `git` and `celestia` commands with the start of each result. The full transcripts are deleted.

Not covered: each real-Agent result is one sample.
