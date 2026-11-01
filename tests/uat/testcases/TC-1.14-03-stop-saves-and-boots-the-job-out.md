# TC-1.14-03: Stop saves, signals and boots the job out

Proves Story 1.14 acceptance criterion 4 on a real runner under a real launchd job: each session gets a
`shutdown` notice, a session that calls `celestia final-save` is SIGTERMed at once and one that does not
is SIGTERMed after 180 s, each is SIGKILLed 10 s later, `session.ended` (`stop`) is written with the
right `final_save` flag, the missed save is logged, the registry entries go, `control.status` answers
`stopped`, and `celestia stop` boots the launchd job out.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-02`).

**Host / environment**: the scratch home of TC-1.14-01. The runner runs under the launchd label
`dev.celestia.cfuat-uat14.runner`, written and bootstrapped by the case (a scratch label, never the
User's own job). Three sessions are registered: two `sleep 900` processes that never save, and one tmux
pane shell (registered as `architect`) that runs `celestia final-save`.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` under the scratch label (verify: `launchctl print "gui/$(id -u)/dev.celestia.cfuat-uat14.runner" | grep "state = running"`)
- [ ] Three sessions are registered with UUID session ids (verify: the registry read prints three agent ids and the ids match `^[0-9a-f-]{36}$`)
- [ ] No stop is recorded yet (verify: `test ! -f "$FACTORY_HOME/registry/stop.json"` exits 0)
- [ ] The tmux pane of the `architect` session answers (verify: `tmux -L celestia list-panes -t uat14b:Architect -F '#{pane_pid}'` prints the registered pid)

---

### TC-1.14-03: One session saves, two do not

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 "Shutdown" (notice → `celestia final-save` or timeout → SIGTERM → SIGKILL after 10 s → kill children → delete the stale socket record → log a missed save); `01-project-structure/configuration.md` (final save 180 s, shutdown grace 10 s); `04-egress-api/macos-host.md` "`celestia stop` sends `control.stop`, then `launchctl bootout`"; `modules/sessions/usecases/advance_stop_usecase.py`; `02-factory-records/session.ended.md`

**Given** the runner serves the scratch home with three registered sessions  
**When** the User runs `celestia stop`, and the `architect` pane runs `celestia final-save`  
```bash
cd "$SCRATCH_CHECKOUT"
(FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" stop > "$RUN_DIR/evidence/tc-1403-stop.txt" 2>&1; \
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-1403-stop.txt") &
sleep 6
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-1403-stop-record-notice.json"
tmux -L celestia send-keys -t uat14b:Architect "FACTORY_HOME=$FACTORY_HOME $FACTORY_HOME/bin/celestia final-save" Enter
sleep 3
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-1403-stop-record-saved.json"
```  
**Then** `control.stop` answered at once, not after the shutdown — verify: the stop record exists within 6 s of the call, with all three steps in `phase: notice`  
**And** every session got a `shutdown` notice — verify: `tail -1 "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"` holds `item: notice` and the summary `The Factory is stopping. Write your Diary, Agent Memory and a Wiki Proposal, then run \`celestia final-save\`.`  
**And** the saved session is SIGTERMed before its timeout — verify: the record holds the `architect` step in `phase: term` with a `final_save_at` and a `term_at` about one tick after it  

**When** the wait runs out for the other two sessions  
**Then** each is SIGTERMed after 180 s and SIGKILLed 10 s later — verify: `ps -p "$PO_PID"` and `ps -p "$REVIEW_PID"` find nothing, and the record holds `term_at` 180 s after `noticed_at` and `finished_at` 10 s after it  
**And** the missed save is logged — verify: `grep "no final save within 180 s" "$FACTORY_HOME/logs/runner.err.log"` prints one line per unsaved session  

**When** `celestia stop` answers  
**Then** it exits 0 and its summary starts `Stopped.` — verify: `grep "exit=0" "$RUN_DIR/evidence/tc-1403-stop.txt"`  
**And** each session has one `session.ended` with reason `stop` — verify: `cat "$FACTORY_HOME/gate/state/.factory/agents/"*/sessions.jsonl | grep -c '"end_reason":"stop"'` prints `3`  
**And** the flag tells the saved session from the others — verify: the `architect` line holds `"final_save":true` and the `po` line `"final_save":false`  
**And** no stale socket record is left — verify: `python3 -c 'import json; print(json.load(open("'$FACTORY_HOME'/registry/sessions.json"))["sessions"])'` prints `[]`  
**And** the launchd job is gone — verify: `launchctl print "gui/$(id -u)/dev.celestia.cfuat-uat14.runner"` fails with `Could not find service`  

**Cleanup**:
```bash
tmux -L celestia kill-session -t uat14b 2>/dev/null || true
rm -rf "$FACTORY_HOME"
```

## Observed (2026-11-01)

1. Stop at `19:04:56`: three notices, three `notice` steps. The `architect` pane ran `celestia
   final-save` at `19:05:02`; the next tick SIGTERMed it at `19:05:03` and recorded its end at
   `19:05:13` with `final_save: true`.
2. `po` and `review-lead` got SIGTERM at `19:07:59` (180 s after the notice) and were SIGKILLed; both
   `sleep` pids were gone, and `runner.err.log` holds one `no final save within 180 s` line for each.
3. Their `session.ended` records at `19:08:09` hold `end_reason: stop` and `final_save: false`.
4. `celestia stop` printed `Stopped. No Agent runs.` with exit 0; the registry holds no session; the
   launchd job is unloaded (`Could not find service`).
5. `advance_stop_usecase` logged `po: pid 35459 ends; its children are none` and the same for the others
   before each SIGKILL: the process tree is recorded before the signal (AD-1).
