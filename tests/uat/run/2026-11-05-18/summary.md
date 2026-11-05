# UAT run 2026-11-05-18 — Story 5.9, TC-5.9-01 material proof

One case, `TC-5.9-01`, run headless on the Tart VM `factory-lab` after the case material was fixed:
the seeded records are journalled before the runner starts (restart, no `fresh`), and the
`commit_pulls` entry carries `merged_at` and `base.ref == "staging"`.

Guest checkout `/Users/admin/celestia-factory`, synced from the host with the AGENTS.md §15 command.
`RUN_DIR` = `/Users/admin/celestia-factory/tests/uat/run/2026-11-05-18`.

## Result

| Case | Result | Checks | Evidence |
| --- | --- | --- | --- |
| TC-5.9-01 | PASS | 11/11 | `evidence/` |

Observed `grade.readiness` row (`.factory/grades/readiness.jsonl`, read back through
`celestia records tail --record readiness --n 1`):

```json
{
  "id": "01a1ac17-255e-7039-8ce6-4f69cec3b08a",
  "time": "2026-11-05T14:22:40.478Z",
  "agent": "runner",
  "kind": "grade.readiness",
  "request_id": "runner:readiness:merge:4135026f7431",
  "sha": "4135026f74319da85ff4eab696bb730f37ef15e0",
  "grade": "gold",
  "trigger": "merge",
  "failed_checks": [],
  "previous": "silver",
  "merge_pr": 61
}
```

- The settle gate held: `tc-5901-early.txt` reads `merge 0` after the first tick, with the check run
  still in progress and no Holdout result.
- The two restarts answered `socket_exit=0` (`tc-5901-restart.txt`, `tc-5901-restart2.txt`), so the
  seeded records were journalled and not archived as stray changes.
- `runner.log` holds one line `readiness of 4135026 is gold`, so the tip got one grade.
- Cleanup ran: the scratch home is gone and the private tmux server is down.

The other three cases were not run; the UAT runner runs them.
