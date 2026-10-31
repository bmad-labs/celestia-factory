# TC-2.3-02: A page over 25,000 tokens stops early and says so

Proves Story 2.3 acceptance criterion 1's size rule on a real runner: a read answers under 25,000 tokens
even when the Agent asks for the largest page the schema allows, and the answer names the cut.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-09`).

**Host / environment**: the scratch Factory home of TC-2.3-01, and the real `celestia` CLI started from a
shell registered as `po`. The Operations Director's diary holds 200 records of about 3,000 characters each,
seeded by `seed-records.py`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The seeded diary has 200 lines (verify: `wc -l < "$FACTORY_HOME/gate/state/.factory/agents/operations-director/diary/entries.jsonl"` prints `200`)

---

### TC-2.3-02: The largest page the schema allows, on a long log

**Priority**: High
**Design Ref**: `03-ingress-api/agent-commands.md` "Size"; `03-ingress-api/rpc/agent.records.tail.md` (`n` 1–200); `03-ingress-api/_api.json` `agent.records.tail`

**Given** the Operations Director's diary holds 200 long records  
**When** the Agent asks for all 200 in one tail  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2302-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" records tail --record diary --agent-id operations-director --n 200 \
    > "$RUN_DIR/evidence/tc-2302-cap.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2302-cap.json"
'
```  
**Then** the answer keeps fewer than 200 records — verify: `head -1 "$RUN_DIR/evidence/tc-2302-cap.json" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["data"]["records"]))'` prints `23`  
**And** the estimate of the answer is under the cap — verify: the same answer through `python3 -c` that sums `len(json.dumps(record, separators=(",", ":")))` and divides by 3 prints a value at or below `25000`  
**And** the answer says where it stopped — verify: the answer's `message` starts `Stopped at the 25,000-token cap: returned the newest 23 of 200 records` and ends `pass a smaller n`  
**And** the newest record is kept and the oldest dropped — verify: the first `text` of the answer starts `178 ` and the last starts `200 `  
**And** the call succeeded — verify: `tail -1 "$RUN_DIR/evidence/tc-2302-cap.json"` prints `exit=0`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2302-agent-pid.txt"
```
