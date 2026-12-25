# UAT run 2026-12-25-04 — an open review comment stops the merge

**Case**: TC-rc-01 PASS.
**Environment**: the VM `factory-lab`, booted headless; the harness `tests/uat/harness/story-3-7/` with its stand-in GitHub and the
real runner. No real GitHub and no Claude Code turn. The VM is off again and the scratch home is removed.

| Check | Observed | Evidence |
| --- | --- | --- |
| Two open findings, then two answers | `last_writer` is `review-lead` for both, then `lab-1-dev` for both | `evidence/tc-rc01-ids.txt`, `evidence/tc-rc01-show-2.json` |
| The approval waits | `CF415`, and the message names both comments | `evidence/tc-rc01-approve-1.json` |
| The Review Lead settles both | the stand-in GitHub holds one resolved thread and one hidden comment, and none before | `evidence/tc-rc01-github-open.json`, `evidence/tc-rc01-github-settled.json` |
| The PR merges | the grade is Gold, and one merge stands on the stand-in GitHub | `evidence/tc-rc01-grade.json`, `evidence/tc-rc01-merge.json` |
