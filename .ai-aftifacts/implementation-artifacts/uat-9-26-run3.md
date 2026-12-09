# UAT 9.26 run 3 — TC-9.26-01

Run folder: `tests/uat/run/2026-12-09-10/`.
VM: `factory-lab`, up. Guest clock 2026-12-09 15:36Z to 17:55Z UTC.
Source: worktree `/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-merge-9-26`,
branch `feat/epic-9-reliability`, head `9fd9b8e7`. Pack `celestia-factory-0.1.0.tgz`, sha256 prefix
`3dfaacb26747aa38`.
Fixture: `tests/uat/run/2026-12-08-02/fixture/setup.sh`, run in the GUI session.
Court auth at start: `Claude Code is logged in (claude.ai)`. Court auth at end: `Claude Code is logged in.`
Guard at start: `normal` (five-hour 19 %).

## Results

| Scenario | Result | Evidence |
| --- | --- | --- |
| 1. a setup branch that commits its Story spec is refused at push | PASS | `evidence/s1-push.txt`, `s1-remote-before.txt`, `s1-remote-after.txt`, `s1-spec-path.txt`, `s1-pushes.jsonl` |
| 2. a merged Setup PR that carried its spec still syncs | FAIL | `evidence/s2-staging-log.txt`, `s2-staging-spec.md`, `s2-run-state.jsonl`, `s2-escalations-all.jsonl` |
| 3. a product-file conflict still asks once | PASS (as written) | `evidence/s3-escalations.jsonl`, `s3-refusals.jsonl` |

### Scenario 1 — PASS

Setup Story used: `todo-cli.toolchain` (operator could not catch `todo-cli.1`: it left `building`
before the operator could act; 2026-12-09 17:13:34 to 17:16:57).

- Tool answer in the Dev transcript, not the Dev's words: `{"status": "refused", "code": "CF202",
  "message": "`.ai-aftifacts/specs/spec-todo-cli/stories/toolchain-python-toolchain.md` is a Ticket
  Tree file; a setup branch carries product files only. Drop that commit from the branch without
  rewriting history, then push again; the file stays on disk and uncommitted."}`.
- Remote branch at `aa34e3a3680f5261b3cc399a9a6b3fde1a6117a8` before and after.
- `pushes.jsonl`: the one `branch.pushed` for this branch holds `aa34e3a3`, not the refused head
  `ebfb627`. No record for the refused head.
- The operator line is recorded in `fixture/s1-operator.txt` as a test step.

### Scenario 2 — FAIL

Setup Story used: `todo-cli.toolchain` (same PR that scenario 1 used).

What worked:

- The sync merged with subject `Merge main into staging; keep staging's Ticket Tree for
  .ai-aftifacts/specs/spec-todo-cli/stories/toolchain-python-toolchain.md` (`e9d45d86`). No `CF609`.
  No `request.refused` record. `evidence/s2-staging-log.txt`.
- `staging` kept its own copy of the spec. `evidence/s2-staging-spec.md`.

What failed:

- The runner never moved the Story to `merged`. `evidence/s2-run-state.jsonl` last line is
  `{"to":"building"}`; no `merged` line.
- The `done` in `s2-staging-spec.md` came from the operator's hand commit `d9b24660`, not from the
  sync. The case says the sync must write it and allows no User git step on `staging`.
- Condition "with no Escalation and no User git step on `staging`" failed.

Cause: issue #191. One line: the runner proves a Setup Story merged only from PRs whose base is
`staging`; a Setup PR targets `main`, so a normal merge commit is invisible and the Story sticks in
`validating`.

What the operator did by hand, and why: after issue #191 recommended option A, the operator set
`status: 'done'` on `.ai-aftifacts/specs/spec-todo-cli/stories/1-readme.md` and
`.../toolchain-python-toolchain.md` on `staging` (commit `d9b24660`), to free Lab 1 for the next
Story. That is an operator workaround, not the product behavior. It also taints this scenario.

### Scenario 3 — PASS as written

- `README.md` changed on `main` (`29fa4766`) and on `staging` (`06a38134`).
- One Escalation opened, issue #192, 45 s after the `main` push:
  `May I merge main into staging? It refused on conflicting paths.` Context: "`main` at
  29fa47660092b0fa35c7470c0226ed9cee1bed74 and `staging` at
  06a38134f039481813c2aed613498085a27ad05f both changed: README.md. The merge was aborted, so
  `staging` did not move." No Ticket Tree path in the context.
- Note: no record holds the code `CF609`. `requests.jsonl` and `escalations.jsonl` both hold zero
  matches. The refusal appears only as the Escalation record.

## Deviations and notes

- Plan PR #179 was approved by a User comment and merged. The court added `todo-cli.toolchain` (setup)
  in a later plan PR (#188) after the readiness gap, so setups `todo-cli.2` and `todo-cli.3` depend on
  it.
- Setup PRs #187 and #189 were merged by normal merge commit, as the fixture's journey asks. This
  triggers the #191 runner bug.
- Issues answered as the User: #180 (restart), #181 (board off), #185 (fix wiki branch), #191 (A).
  Merged as the User: #182, #183, #187, #189.
- Health during the run: `board:sync` (Projects v2 #1 missing until #182), `publishing.loop` (wiki
  branch reuse, #186), `run:todo-cli.1:validating` (the #191 bug).

## Cleanup

- `celestia stop`: done. `Stopped. No Agent runs.`
- `main` and `staging` README test commits reverted and pushed. Heads: `main 40c1ff3f`,
  `staging f9e30ae8`.
- Local branches `uat-9-26`, `uat-9-26-s3`, `uat-9-26-setup-done`, `cleanup-s3` deleted.
- Scenario 3 issue #192 closed with a comment naming this case.
- `/tmp/gh-cred.sh` and `/tmp/celestia-factory-0.1.0.tgz` deleted.
- VM left running for the next case, as the leader asked.

## Unverified

- The court auth was not re-tested after stop; `celestia auth` on the stopped court answers
  `Claude Code is logged in.`
- Scenario 2's product behavior is neither confirmed nor refuted past the merge commit: the sync
  kept the path and merged, then the run-state step failed.
