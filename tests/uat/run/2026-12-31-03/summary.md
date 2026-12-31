# UAT run 2026-12-31-03

VM `factory-lab`, branch `feat/clear-github-messages`, the uncommitted tree on `7474d2fd`. The real `celestia` CLI and runner; GitHub is the stand-in and the origin is a local folder. No real Agent wrote a text.

| Case | Result |
| --- | --- |
| TC-4.5-08 | PASS |
| TC-11.2-01 | PASS |
| TC-um-01 scenario 1 | PASS for the body; NOT RUN for the page on GitHub |
| TC-um-01 scenario 2 | PASS |
| TC-um-01 scenario 3 | NOT RUN: it needs a live court; this change does not touch it |
| TC-um-02 scenario 1 | PASS for the body of the Story PR; NOT RUN for the Setup PR and for the page on GitHub |
| TC-um-02 scenario 2 | PASS |
| TC-um-02 scenario 3 | PASS for two heads, in TC-11.2-01; NOT RUN for the third |
| TC-um-02 scenario 4 | PASS for the open blocks in the text; NOT RUN for the page on GitHub |

| Step | Observed | Evidence |
| --- | --- | --- |
| Story PR | one PR; summary, "Your turn", picture, table, `## Built`, `## Decided`, `Closes #40`, in this order | `evidence/tc-4508-gh-calls.jsonl`, `evidence/um02-pr-body.md` |
| Refusals of `pr open` | no `explanation`, an `explanation` on a Plan PR and a record id behind a fence: each `CF101`, no new PR | `evidence/um02-s2*` |
| Question | question, replies, reason, default, picture, work, problem, closed `Technical details`; no `work` and a record id: each `CF101` | `evidence/um01-ask*` |
| Blueprint review | the review of a new head edits the one comment; the comment names the reviewed commit | `evidence/tc-1121-comments*.txt`, `evidence/tc-1121-head.txt` |
| Issue of the day | one row for each merge, one open block for each review | `evidence/tc-1121-issue.txt` |
| Pictures | Mermaid 11.17.2 on the host draws the three kinds; the two of the runner have a title and a description | `evidence/um02-pictures.png` |
| GitHub | the four texts are in issue 225 of the private scratch repo; the page code of GitHub marks 5 Mermaid pictures, 3 tables, 2 open and 2 closed blocks | read through the API |

Not covered: the drawn page on GitHub. The browser of the guest has no GitHub sign-in. Issue 225 stays open for the User to look at.
