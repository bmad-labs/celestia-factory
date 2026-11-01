# TC-2.4-02: A Lab Agent keeps its Handover Note in its Lab's folder

Proves `<agent-dir>` for a Handover Note (D25) on a real runner: a Lab Agent's note lands in
`.factory/labs/lab-<n>/agents/<id>/handover/notes.jsonl`, never in the shared `agents/<id>/` folder, and its own
boot read returns that note.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-11`).

**Host / environment**: the scratch home of TC-2.4-01 and the same real runner. A second shell registers itself
as `lab-1-dev` with Role `dev`, so the process tree binds to that Agent.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] No `lab-1-dev` file exists yet (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/handover/notes.jsonl"`)

---

### TC-2.4-02: A checkpoint from `lab-1-dev` lives under its Lab

**Priority**: High
**Design Ref**: `02-factory-records/handover.written.md`; `README.md` D25 (`<agent-dir>`); `05-claude-code-integration/compaction.md` "Flow" step 1

**Given** no session named `lab-1-dev` is registered yet  
**When** a shell registers itself as `lab-1-dev` and saves one checkpoint, then reads its own newest note  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2402-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  C="$FACTORY_HOME/bin/celestia"
  "$C" handover write --request-id lab-1-dev:checkpoint:0001 --scope checkpoint \
    --text "## Doing - building 2-4; Next - the review" \
    > "$RUN_DIR/evidence/tc-2402-checkpoint.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2402-checkpoint.json"
  "$C" records tail --record handover --n 1 > "$RUN_DIR/evidence/tc-2402-tail.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2402-tail.json"
  cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/handover/notes.jsonl" \
    "$RUN_DIR/evidence/tc-2402-lab-handover.jsonl"
  find "$FACTORY_HOME/gate/state/.factory/agents" -name "notes.jsonl" -path "*lab-1-dev*" \
    > "$RUN_DIR/evidence/tc-2402-shared-folder.txt" 2>&1
'  
**Then** the write answers `record_id` and exits 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2402-checkpoint.json"` carries `"code": "CF000"`, `tail -1` prints `exit=0`  
**And** the note is in the Lab folder, stamped `lab-1-dev` — verify: `evidence/tc-2402-lab-handover.jsonl` holds one line with `"agent":"lab-1-dev"`, `"scope":"checkpoint"` and the text  
**And** nothing of that Agent is in the shared `agents/` folder — verify: `evidence/tc-2402-shared-folder.txt` is empty  
**And** the Agent's own boot read answers that note whole — verify: `head -1 "$RUN_DIR/evidence/tc-2402-tail.json"` carries `"records": [{` with `"agent": "lab-1-dev"` and `"scope": "checkpoint"`, `tail -1` prints `exit=0`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2402-agent-pid.txt"
```

## Observed (2026-11-01)

1. The checkpoint answered `record_id` `01a19465-a5ab-7615-bb5e-998749af454b` and exit 0; the file
   `labs/lab-1/agents/lab-1-dev/handover/notes.jsonl` held one `handover.written` line, `agent` `lab-1-dev`,
   `scope` `checkpoint`.
2. `find` under `agents/` for a `lab-1-dev` notes file printed nothing: a Lab Agent never writes the shared
   folder D25 keeps for shared Agents. The only two Handover files of the home are
   `agents/po/handover/notes.jsonl` and `labs/lab-1/agents/lab-1-dev/handover/notes.jsonl`.
3. `records tail --record handover --n 1`, run by that Agent, answered the same note whole, exit 0 — the read
   a Role skill's boot step 1 makes.
