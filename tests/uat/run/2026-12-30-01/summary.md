# UAT run 2026-12-30-01 — who merges a Blueprint change

**Cases**: TC-pq-03 PASS, TC-9.30-01 PASS. TC-11.1-01: every check of that time held, but one result showed a fault of the harness,
so run `2026-12-30-02` replaces it.
**Environment**: the VM `factory-lab`, booted headless; the harness `tests/uat/harness/story-3-7/` with its stand-in GitHub and the
real runner. No real GitHub and no Claude Code turn. The VM is off again and the scratch home is removed.

| Check | Observed | Evidence |
| --- | --- | --- |
| TC-pq-03: the marks of five PRs | `61` silver and Manual, `62` bronze and Manual, `63` Manual, none on `64` and `65` | `evidence/tc-pq03-labels.txt` |
| TC-pq-03: two more loops | 3 writes of `Manual` and 1 of `bronze`, so no second write | `evidence/tc-pq03-writes.txt` |
| TC-9.30-01: a Proposal and a design PR | both on `main` after the verdict, nothing before it, one issue with both rows | `evidence/tc-9301-71.txt`, `evidence/tc-9301-72.txt`, `evidence/tc-9301-issues.txt` |
| TC-9.30-01: six refusals | `CF304`, `CF401` label, `CF202`, `CF999`, `CF101`, `CF401` switch; `main` did not move | `evidence/tc-9301-refusals.txt` |
| TC-11.1-01: PR 83 after `bronze_approver = "factory"` | the User stayed the assignee: the stand-in `gh pr list` gave no `assignees` | `evidence/tc-1111-marks-factory.txt` |
