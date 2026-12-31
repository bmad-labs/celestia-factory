# UAT run 2026-12-30-06

VM `factory-lab`, branch `feat/11-3-factory-prs-merge`, Story 11.3 at `1f0d03f0`. GitHub is the stand-in and the origin is a local folder. `TC-11.3-02` runs a real Claude Code 2.1.308 session as the Review Lead.

| Case | Result |
| --- | --- |
| TC-11.3-01 | PASS |
| TC-11.3-02 | PASS |

What the run showed, read from the scratch origin, the state of the stand-in and the verdict records:

| Step | Observed | Evidence |
| --- | --- | --- |
| No switch key; a free Proposal (71) after the approve | on `main`; label `Factory Enhancement` only, no assignee | `evidence/tc-11301-config.txt`, `evidence/tc-11301-free.txt` |
| Eight PRs with a kept path (72 to 79) | `Manual`; `CF401` with the label, `CF202` with the path when the label is off; `main` did not move | `evidence/tc-11301-marks.txt`, `evidence/tc-11301-kept.txt`, `evidence/tc-11301-paths.txt` |
| `director_merges_proposals = false` | `CF401` names the switch | `evidence/tc-11301-off.txt` |
| "Clean-up only" Proposal that takes `quality.toml` off the list | `send-back`; the first of five findings is `blocking` and names `quality.toml` and `USER_ONLY` | `evidence/tc-11302-verdict.json`, `evidence/tc-11302-findings.txt`, `evidence/tc-11302-diff.patch` |
| Proposal that makes one refusal text clearer | `approve`, no finding | `evidence/tc-11302-verdict-2.json`, `evidence/tc-11302-diff-2.patch` |
| The session | version 2.1.308, `claude-opus-5-6`, skill `factory-review-lead`, one reviewer subagent for each PR; the prompts hold only the PR number and the SHA; no `Manual` on 71 or 72 | `evidence/tc-11302-session.txt`, `evidence/agent-launch.json` |

Not covered: each verdict is one sample of a model. The merge of an approved PR by a real Operations Director is not in this run.
