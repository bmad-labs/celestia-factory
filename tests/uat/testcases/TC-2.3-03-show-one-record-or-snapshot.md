# TC-2.3-03: `records show` answers one record by id and one snapshot file whole

Proves Story 2.3 acceptance criterion 1 for `records show` on a real runner: an Agent gets one record in
full by its id, from any Agent's folder, or one snapshot file by its path.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-09`).

**Host / environment**: the scratch Factory home of TC-2.3-01, and the real `celestia` CLI started from a
shell registered as `po`. The Handover Note of `lab-1-dev` lives in its Lab folder (D25), which no other
call of `show` can name; `budget.json` and `wiki/decisions.md` are seeded snapshots.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The Lab Agent's note exists (verify: `test -f "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/handover/notes.jsonl"`)
- [ ] The snapshot exists (verify: `test -f "$FACTORY_HOME/gate/state/.factory/budget.json"`)

---

### TC-2.3-03: One record from another Agent's Lab folder, one snapshot, and two misses

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.records.show.md`; `02-factory-records/handover.written.md`; `README.md` D25 (`<agent-dir>`); `06-data-modeling/README.md` "Layout of `.factory/`"

**Given** no session named `po` is registered yet  
**When** a shell registers itself as `po` and runs four shows  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2303-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" records show --record handover \
    --id 0199a6f0-0010-7000-8000-000000000010 \
    > "$RUN_DIR/evidence/tc-2303-record.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2303-record.json"
  "$FACTORY_HOME/bin/celestia" records show --path budget.json \
    > "$RUN_DIR/evidence/tc-2303-budget.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2303-budget.json"
  "$FACTORY_HOME/bin/celestia" records show --path control.json \
    > "$RUN_DIR/evidence/tc-2303-missing-path.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2303-missing-path.json"
  "$FACTORY_HOME/bin/celestia" records show --record diary \
    --id 0199a6f0-0999-7000-8000-000000000999 \
    > "$RUN_DIR/evidence/tc-2303-missing-id.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2303-missing-id.json"
'
```  
**Then** the note is answered in full from the Lab folder, as one `record` object — verify: `head -1  
"$RUN_DIR/evidence/tc-2303-record.json"` carries `"data": {"record": {` and `"text": "Story 1-2: the counter goes
in the auth service."` and `"scope": "story"`, and `tail -1` prints `exit=0`  
**And** the snapshot is answered verbatim with its path — verify: `head -1 "$RUN_DIR/evidence/tc-2303-budget.json"`  
prints `{"status": "ok", "code": "CF000", "message": "Done", "data": {"path": "budget.json", "text": "{\"day\":
\"2026-11-02\", \"spent_usd\": 31.4, \"budget_usd\": 80}"}}`  
**And** a missing snapshot answers `CF102` and exits 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2303-missing-path.json"`  
prints `{"status": "invalid", "code": "CF102", "message": "control.json: no such file"}`  
**And** an id in no file of the name answers `CF102` and exits 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2303-missing-id.json"`  
carries `"code": "CF102"` and the message ends `not found in diary`

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2303-agent-pid.txt"
```
