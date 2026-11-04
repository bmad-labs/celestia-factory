# UAT run 2026-11-04-09 — Story 4.8

| Fact | Value |
| --- | --- |
| VM | `factory-lab`, headless (`tart-box start`, no GUI, no desktop step) |
| Guest | `admin@Manageds-Virtual-Machine.local`, macOS 15.7.7, `192.168.64.50` |
| Checkout | `/Users/admin/celestia-factory` |
| Host SHA | `36ec3d3e6010ee4a8ade00b9d812f44ba9effdbe` (`36ec3d3`), working tree dirty with the Story 4.8 changes |
| Sync point | host working tree → guest, `rsync -an --delete` (with the documented excludes) reported 0 lines |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-09`, copied to `tests/uat/run/2026-11-04-09/evidence/` |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37` |
| Real Claude Code turn | none; the `claude` stand-in slept |

## Results

| Case | Result | Checks | Evidence |
| --- | --- | --- | --- |
| TC-4.8-01 | PASS | 10/10 | `evidence/tc-4801-*.txt`, `tc-4801-state.jsonl`, `tc-4801-session-records.jsonl` |
| TC-4.8-02 | PASS | 5/5 | `evidence/tc-4802-checks.txt`, `tc-4802-at-three.json`, `tc-4802-at-four.json`, `tc-4802-parked.json` |
| TC-4.8-03 | FAIL | 4/6 | `evidence/tc-4803-checks.txt`, `tc-4803-boot.exit`, `tc-4803-boot.json`, `tc-4803-boot.txt`, `runner.log`; retry in `evidence/tc-4803-retry/` |

## Failures

### TC-4.8-03 — the Dev Agent's boot is refused `CF207`

The third When block runs the boot from the pane the case registered as `lab-1-dev`:

```bash
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" run set < "$RUN_DIR/tc-4803-boot.json" > "$RUN_DIR/evidence/tc-4803-boot.json" 2>&1
echo "boot_exit=\$?" > "$RUN_DIR/evidence/tc-4803-boot.exit"
```

Observed, `evidence/tc-4803-boot.exit` and `evidence/tc-4803-boot.json` line 1:

```
boot_exit=3
{"status": "refused", "code": "CF207", "message": "This process is not inside a session the Factory runner started"}
```

`evidence/tc-4803-boot.txt` line 1 shows the state record did not move:

```
boot lab-1-dev claimed claimed 4 3
```

Cause: the runner's loop dispatched the Story itself. `evidence/runner.log:3` is the next tick refusing a
second dispatch because the session that first launch created holds the Story:

```
2026-11-04 00:44:42,328 WARNING celestia.modules.delivery.commands.handlers.dispatch_story_handler: 4-8: the dispatch was refused and the next loop retries it: a live Dev Agent session 82e32e4f-90a2-4595-999b-e72d7531ab3f holds Story 4-8
```

That launch wrote a new registry entry for `agent_id` `lab-1-dev` (`Domain 1 Dev Agent`, its own tmux
window), replacing the entry `write-session.py` wrote for the case's pane. The pane's `celestia run set`
then matched no session, `bind_caller` answered the User, and `run.set` refuses the User as `CF207`.

The dispatch was not refused first because `live_dev_session`
(`runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:133`) treats a session as live
only while it holds the session lock, and the case's `write-session.py` entry holds no lock.

Both counter checks passed before the boot step:

```
validating 0 validating claimed 2 2
reviewing 0 reviewing claimed 2 3
```

A second verbatim attempt in `/tmp/cfuat-run/2026-11-04-09-retry` failed the same way: `boot_exit=3`,
`CF207`, and `evidence/tc-4803-retry/runner.log:4` names the launched session
`a183e37c-0c5b-4022-81ee-5e90f21d423d`. The failure is not random.

This is a case-material race, not a product defect: a `claimed` Story always dispatches its own Dev
Agent, so the case must take the boot from the dispatched pane, or hold the session lock before the
claim is seeded. The case needs a correction through `bmad-correct-course`.

## Cleanup

Every case ran its Cleanup block. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37`
process runs, the private `tmux -L celestia` server is stopped, and no `claude-stand-in` process runs.
The only process left is the guest's own runner for the scratch product repo (pid 423, started
00:35:59, before this run); this run did not start it and does not stop it. The VM stays running.
