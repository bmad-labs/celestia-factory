# TC-2.5-05: The restore message, the checkpoint read, and the quiet baseline

Proves Story 2.5 acceptance criteria 4 and 5, first half, on a real runner: the `SessionStart` report with
source `compact` moves the session to `restore-sent`, the next tick sends `compaction.md`'s restore message
through the wake path, the Agent's `celestia records show` of that checkpoint ends the step, and the first
idle tick after the restore saves `quiet_baseline_cost_usd` from the meter.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01, the private pane of
TC-2.5-04, and the real `celestia records show`. The state is seeded at `restore-sent` with the checkpoint
a real `celestia handover write` just wrote; the runner must be freshly started for this case, because the
five-minute pacing of the restore carries no state file field and is kept in runner memory.

## Preconditions

- [ ] The runner was started less than five minutes ago, so no restore message is in flight (verify: `head -1 "$RUN_DIR/evidence/runner.log"` is older than five minutes only if the runner was restarted for this case)
- [ ] The bell of `po` is absent (verify: `test ! -e "$FACTORY_HOME/registry/doorbell/po.bell"`)
- [ ] The session has no `quiet_baseline_cost_usd` yet (verify: `! grep -q quiet_baseline "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json"`)

---

### TC-2.5-05: The message names the checkpoint, the read ends the restore, the baseline is saved

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" steps 3 and 4, "What the Agent sees", "Quiet sessions (D27)"; `02-factory-records/handover.written.md` "Checkpoint before compaction"

**Given** a `po` session registered `idle` with a meter reading of 150,000 tokens at 4.21 USD and a state at `restore-sent` for a checkpoint on disk  
**When** the tick sends the restore message, the Agent reads that checkpoint, and the next idle tick runs  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z
  session=$(python3 "$RUN_DIR/session-id.py" po)
  "$FACTORY_HOME/bin/celestia" handover write --request-id po:checkpoint:uat-9 --scope checkpoint --text "## Doing
- merging 1-2; waiting for the merge outcome" > "$RUN_DIR/evidence/tc-2505-checkpoint.json"
  checkpoint=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))[\"data\"][\"record_id\"])" "$RUN_DIR/evidence/tc-2505-checkpoint.json")
  echo "$checkpoint" > "$RUN_DIR/evidence/tc-2505-checkpoint-id.txt"
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 150000
  python3 "$RUN_DIR/seed-state.py" "$session" restore-sent 0 "$checkpoint"
  rm -f "$FACTORY_HOME/registry/doorbell/po.bell"
  sleep 12
  cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-2505-bell.txt"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2505-state-after-message.json"
  "$FACTORY_HOME/bin/celestia" records show --record handover --id "$checkpoint" > "$RUN_DIR/evidence/tc-2505-read.json"
  echo "exit=$?" > "$RUN_DIR/evidence/tc-2505-read-exit.txt"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2505-state-after-read.json"
  sleep 10
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2505-state-after-baseline.json"
'  
**Then** the bell carries the exact restore message, naming the checkpoint and the fixed agent id — verify: `cat "$RUN_DIR/evidence/tc-2505-bell.txt"` equals ``[factory-wake id=w-1] This session was just compacted. Restore your state: read checkpoint <id> with `celestia records show --record handover --id <id>` and your recent Diary with `celestia records tail --record diary --agent-id po --n 20`, then continue your task. Do not reply to this message.``  
**And** the state is still `restore-sent` until the read — verify: `python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['phase'])" "$RUN_DIR/evidence/tc-2505-state-after-message.json"` prints `restore-sent`  
**And** the real `records show` of that checkpoint answers it and ends the step — verify: `cat "$RUN_DIR/evidence/tc-2505-read-exit.txt"` prints `exit=0`, and the state's phase after the read is `normal`  
**And** the next idle tick saves the quiet baseline from the meter — verify: `python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['quiet_baseline_cost_usd'])" "$RUN_DIR/evidence/tc-2505-state-after-baseline.json"` prints `4.21`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json" "$FACTORY_HOME/registry/doorbell/po.bell"
```

## Observed (2026-11-01)

1. The bell held `[factory-wake id=w-1] This session was just compacted. Restore your state: read
   checkpoint 01a19549-00ae-72b6-b315-8ae49e79812e with `celestia records show --record handover --id
   01a19549-00ae-72b6-b315-8ae49e79812e` and your recent Diary with `celestia records tail --record diary
   --agent-id po --n 20`, then continue your task. Do not reply to this message.`
2. `celestia records show --record handover --id 01a19549-…` answered the record with `scope: checkpoint`;
   the state file then read `phase: normal` with the same `last_checkpoint_id`.
3. Ten seconds later the state carried `quiet_baseline_cost_usd: 4.21`, the meter's `cost_usd`, at the
   first idle tick after the restore.
