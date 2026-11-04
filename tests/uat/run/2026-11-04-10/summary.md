# UAT run 2026-11-04-10 — Story 4.8, corrected TC-4.8-03

| Fact | Value |
| --- | --- |
| VM | `factory-lab`, headless (`tart-box start`, no GUI, no desktop step); left running |
| Guest | `admin@Manageds-Virtual-Machine.local`, macOS 15.7.7, `192.168.64.50` |
| Checkout | `/Users/admin/celestia-factory` (no `.git`; the tree is the host working tree) |
| Host SHA | `36ec3d3e6010ee4a8ade00b9d812f44ba9effdbe` (`36ec3d3`), working tree dirty with the Story 4.8 changes |
| Sync point | host working tree → guest, `rsync -an --delete` (with the documented excludes) reported 0 lines |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-10`, copied to `tests/uat/run/2026-11-04-10/evidence/` |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37` |
| Real Claude Code turn | none; the `claude` stand-in slept |

## Results

| Case | Result | Checks | Evidence |
| --- | --- | --- | --- |
| TC-4.8-01 | PASS (carried from `tests/uat/run/2026-11-04-09/`) | 10/10 | `tests/uat/run/2026-11-04-09/evidence/tc-4801-*` |
| TC-4.8-02 | PASS (carried from `tests/uat/run/2026-11-04-09/`) | 5/5 | `tests/uat/run/2026-11-04-09/evidence/tc-4802-checks.txt`, `tc-4802-at-three.json`, `tc-4802-at-four.json`, `tc-4802-parked.json` |
| TC-4.8-03 | PASS | 6/6 | `evidence/tc-4803-checks.txt`, `tc-4803-launched.txt`, `tc-4803-lock.txt`, `tc-4803-boot.exit`, `tc-4803-boot.txt`, `tc-4803-boot.json`, `tc-4803-registry.json`, `runner.log` |

TC-4.8-03 observed, verbatim from the case's own evidence files:

```
validating 0 validating claimed 2 2
reviewing 0 reviewing claimed 2 3
launched=bdf2483f-3fb3-476a-b448-4cf863557d98
locked=1
boot_exit=0
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id": "01a1a414-712b-7143-a538-1861fd154aa2", "from": "claimed", "to": "building"}}
boot lab-1-dev claimed building 4 3
```

The correction works. The claim's dispatch launched `lab-1-dev` session `bdf2483f-3fb3-476a-b448-4cf863557d98`
and that launch holds the session lock (`tc-4803-lock.txt`: `locked=1`). `runner.log:3` is the next loop
refusing a second dispatch:

```
2026-11-04 01:02:45,407 WARNING celestia.modules.delivery.commands.handlers.dispatch_story_handler: 4-8: the dispatch was refused and the next loop retries it: a live Dev Agent session bdf2483f-3fb3-476a-b448-4cf863557d98 holds Story 4-8
```

So the pane's `lab-1-dev` entry kept the launched id and the boot bound to it: `run set` answered `ok`, and
the `claimed → building` record kept `lab_loop` 4 and `review_cycle` 3.

## Notes

- The first attempt ran the three blocks in separate shells, so the DM session pid did not match the
  caller and both claims were refused `CF207`. That attempt is not evidence; `/tmp/cfuat-run/2026-11-04-10`
  was emptied and the whole case ran again in one shell, as the case intends.

## Cleanup

The case's Cleanup block ran: `tmux -L celestia kill-window -t uat-4803`, the evidence `tc-4803-*.json`
removed from the guest folder (the host copy is kept), and `stop-harness.sh` printed `tmux_stopped=0`,
`home_removed=0`. No `/tmp/cfuat-37`, no `runner_app.py --home /tmp/cfuat-37`, no `tmux -L celestia`
server, and no `claude-stand-in` process remain. The VM stays running.
