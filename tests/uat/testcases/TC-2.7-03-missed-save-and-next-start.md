# TC-2.7-03: No final save is logged with its Agent and reason, and the next session reads the last save

Proves Story 2.7 acceptance criterion 3 on a real runner: two sessions that never call
`celestia final-save` are stopped after 180 s, the runner logs one missed save per session naming the
Agent and the reason, `session.ended` carries `final_save: false`, and a later session of the same Agent
reads the Diary and the Memory its last save wrote.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-20`).

**Host / environment**: the scratch home of TC-2.7-01, the same runner (`--repo acme/uat27`). Two
`sleep 900` processes are registered as `po` and `architect`, so the runner's SIGTERM and SIGKILL act on
real processes; `call.py` sends `control.stop` from the run shell. The `po` Diary entry and Memory note
come from TC-2.7-01, before its final save.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The `po` Diary holds the entry TC-2.7-01 saved (verify: `grep -c "Final save before the stop" "$FACTORY_STATE/agents/po/diary/entries.jsonl"` prints `1`)

---

### TC-2.7-03: Two sessions, no save, and the next start

**Priority**: Critical
**Design Ref**: `epics.md` Story 2.7 acceptance criterion 3; `02-factory-records/session.ended.md` `final_save`; `01-project-structure/configuration.md` "Final save timeout 180 s"; `01-project-structure/README.md` boot read order (D19)

**Given** two registered sessions that never save  
**When** the stop waits out its 180 s  
```bash
sh -c '
  E="$RUN_DIR/evidence"
  sleep 900 & PO_PID=$!
  SESSION_PID=$PO_PID python3 "$RUN_DIR/write-session.py" po po "Nahida" > /dev/null
  sleep 900 & ARCH_PID=$!
  SESSION_PID=$ARCH_PID python3 "$RUN_DIR/write-session.py" architect architect "Alhaitham" > /dev/null
  echo "po_pid=$PO_PID architect_pid=$ARCH_PID" > "$E/tc-2703-pids.txt"
  sleep 5
  cp "$RUN_DIR/evidence/runner.log" "$E/tc-2703-runner.log"
  for pid in $PO_PID $ARCH_PID; do
    if ps -p "$pid" > /dev/null; then echo "$pid alive"; else echo "$pid gone"; fi
  done > "$E/tc-2703-processes-before.txt" 2>&1
' &
CASE_PID=$!
sleep 2
python3 "$RUN_DIR/call.py" control.stop > "$E/tc-2703-stop.json" 2>&1
python3 "$RUN_DIR/wait-phase.py" notice po architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2703-notice.txt" 2>&1
python3 "$RUN_DIR/wait-phase.py" term po architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2703-term.txt" 2>&1
python3 "$RUN_DIR/wait-phase.py" done po architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2703-after.txt" 2>&1
cp "$E/runner.log" "$E/tc-2703-runner.log"
cat "$FACTORY_STATE/agents/po/sessions.jsonl" > "$E/tc-2703-po-sessions.jsonl" 2>/dev/null
cat "$FACTORY_STATE/agents/architect/sessions.jsonl" > "$E/tc-2703-architect-sessions.jsonl" 2>/dev/null
PO_PID="$(sed -n 's/po_pid=\([0-9]*\).*/\1/p' "$E/tc-2703-pids.txt")"
ARCH_PID="$(sed -n 's/.*architect_pid=\([0-9]*\).*/\1/p' "$E/tc-2703-pids.txt")"
for pid in "$PO_PID" "$ARCH_PID"; do
  if ps -p "$pid" > /dev/null; then echo "$pid alive"; else echo "$pid gone"; fi
done > "$E/tc-2703-processes.txt" 2>&1
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po "Nahida" > /dev/null
  "$FACTORY_HOME/bin/celestia" records tail --record diary --n 1 > "$RUN_DIR/evidence/tc-2703-next-session-diary.txt" 2>&1
  "$FACTORY_HOME/bin/celestia" memory list > "$RUN_DIR/evidence/tc-2703-next-session-memory.txt" 2>&1
'
wait "$CASE_PID"
```
**Then** both sessions were SIGTERMed 180 s after the notice — verify: `"$RUN_DIR/evidence/tc-2703-term.txt"` holds `phase=term` for both and `notice_to_sigterm_s` of about 180-185  
**And** both processes are gone after the grace — verify: `"$RUN_DIR/evidence/tc-2703-processes.txt"` prints `gone` twice  
**And** the runner logged one missed save per session, naming the Agent and the reason — verify: `grep "no final save within 180 s before stop" "$RUN_DIR/evidence/tc-2703-runner.log"` prints one `po:` line and one `architect:` line  
**And** each `session.ended` says the save was missed and names the reason — verify: `"$RUN_DIR/evidence/tc-2703-po-sessions.jsonl"` holds `"end_reason":"stop"` and `"final_save":false`  
**And** the next `po` session reads what the last save wrote — verify: `"$RUN_DIR/evidence/tc-2703-next-session-diary.txt"` holds "Final save before the stop" and `"$RUN_DIR/evidence/tc-2703-next-session-memory.txt"` holds "seed user"  

**Cleanup**:
```bash
pkill -f "sleep 900" 2>/dev/null || true
```

## Observed (2026-11-01)

1. The notice arrived at `05:17:45`; both steps were `term` at `05:20:48`, `notice_to_sigterm_s 183.0`,
   and `done` at `05:20:58`, when the stop finished.
2. Both `sleep` pids (`53236`, `53238`) were gone, checked before and after the grace.
3. `runner.log` held `po: no final save within 180 s before stop; …` and the same line for `architect`.
4. Each `sessions.jsonl` held one `session.ended` with `end_reason: stop` and `final_save: false` beside
   the `final_save: true` of the earlier session of the same Agent.
5. A new `po` shell read the Diary entry "Final save before the stop: the Lab Wikis carry the seed-user
   lesson." and the Memory note "One seed user serves every test, so the Lab Wikis agree." — both written
   by TC-2.7-01 before its save.
