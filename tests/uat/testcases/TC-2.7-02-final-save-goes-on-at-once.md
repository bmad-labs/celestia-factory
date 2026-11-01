# TC-2.7-02: A final save lets the runner go on at once

Proves Story 2.7 acceptance criterion 2 on a real runner: `celestia final-save` inside the 180 s wait
marks the step saved, and the next tick sends SIGTERM instead of waiting out the timeout.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-20`).

**Host / environment**: the scratch home of TC-2.7-01, the same runner (`--repo acme/uat27`). The case
shell registers itself as `architect`; `call.py` sends `control.stop` from the run shell, which is
registered as no session; `stop-times.py` prints the step times from `registry/stop.json`, and
`wait-phase.py` waits for the step to reach a phase.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The last stop is finished (verify: the record's `stopping` is `false`, or `stop.json` is absent)

---

### TC-2.7-02: Save, then the signal

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md` "`ConfirmFinalSaveUseCase`"; `02-factory-records/session.ended.md`; `01-project-structure/configuration.md` "Final save timeout 180 s"

**Given** one registered `architect` session and a stop that just sent its notice  
**When** the session calls `celestia final-save`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" architect architect "Alhaitham" > /dev/null
  sleep 10
  E="$RUN_DIR/evidence"
  cp "$FACTORY_STATE/agents/architect/inbox.jsonl" "$E/tc-2702-inbox.jsonl"
  python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2702-notice.txt" 2>&1
  "$FACTORY_HOME/bin/celestia" final-save > "$E/tc-2702-final-save.json" 2>&1 <<JSON
{"request_id": "architect:final-save:tc2702"}
JSON
  echo "exit=$?" >> "$E/tc-2702-final-save.json"
' &
CASE_PID=$!
sleep 2
python3 "$RUN_DIR/call.py" control.stop > "$E/tc-2702-stop.json" 2>&1
python3 "$RUN_DIR/wait-phase.py" term architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2702-term.txt" 2>&1
python3 "$RUN_DIR/wait-phase.py" done architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2702-after.txt" 2>&1
wait "$CASE_PID"
```
**Then** the call is acknowledged — verify: `head -1 "$RUN_DIR/evidence/tc-2702-final-save.json"` holds `"code": "CF000"` and `"acknowledged": true`, and the last line prints `exit=0`  
**And** the step was still `notice` before the call — verify: `grep phase=notice "$RUN_DIR/evidence/tc-2702-notice.txt"` prints one line  
**And** the step is `term` within one tick after the save — verify: `grep phase=term "$RUN_DIR/evidence/tc-2702-term.txt"` prints one line and its `save_to_sigterm_s` is at most 6  
**And** the wait did not run its 180 s — verify: `notice_to_sigterm_s` in the same file is well under 180  
**And** the stop then finished — verify: `"$RUN_DIR/evidence/tc-2702-after.txt"` holds `phase=done` and `stopping False`  

**Cleanup**: none; the case ends its own session.

## Observed (2026-11-01)

1. `celestia final-save` answered `CF000` with `acknowledged: true` and exit 0.
2. The notice arrived at `05:17:20`; the save was written at `05:17:28` and the step was `term` at
   `05:17:32`: `save_to_sigterm_s 4.0`, one tick, and `notice_to_sigterm_s 12.0`, far under 180.
3. The step reached `done` after the 10 s grace and the stop finished, so the Factory reported `stopped`.
