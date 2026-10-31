# TC-2.2-04: A Lab Agent keeps its Diary and Memory in its Lab's folder

Proves Story 2.2 acceptance criterion 3 on a real runner: a shared Agent writes
`.factory/agents/<id>/`, and a Lab Agent named `lab-1-dev` writes `.factory/labs/lab-1/agents/lab-1-dev/`,
the folder D25 gives it and the one `celestia records tail` reads.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-10`).

**Host / environment**: the scratch Factory home of TC-2.2-01 at `/tmp/cfuat-22/home`, served by the real
`runner_app.py`, and a shell registered as `lab-1-dev` with Role `dev`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] No file exists under `agents/lab-1-dev/` or `labs/lab-1/agents/lab-1-dev/` (verify: `find "$FACTORY_HOME/gate/state/.factory" -path "*lab-1-dev*"` prints nothing)

---

### TC-2.2-04: A Lab Agent writes under its Lab

**Priority**: High
**Design Ref**: `designs/README.md` D25 (canon Identifiers); `02-factory-records/README.md` `<agent-dir>`; `01-project-structure/modules.md` `memory`

**Given** no session named `lab-1-dev` is registered yet  
**When** a shell registers itself as `lab-1-dev` with Role `dev`, adds a Diary entry and a Memory note, then lists its Memory  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$FACTORY_HOME/bin/celestia" diary add --request-id "lab-1-dev:diary:0001" --entry journal \
    --text "Story 1-2: built the login form in the Lab worktree." \
    > "$RUN_DIR/evidence/tc-2204-diary.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2204-diary.json"
  "$FACTORY_HOME/bin/celestia" memory add --request-id "lab-1-dev:memory:0001" --topic "test database" \
    --text "Use a fresh database name per run, or the lock counter from the last run leaks in." \
    > "$RUN_DIR/evidence/tc-2204-memory.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2204-memory.json"
  "$FACTORY_HOME/bin/celestia" memory list > "$RUN_DIR/evidence/tc-2204-list.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2204-list.json"
'
```  
**Then** both writes answer ok and exit 0 — verify: `tc-2204-diary.json` and `tc-2204-memory.json` each carry `"code": "CF000"` and `exit=0`  
**And** the Diary is the Lab Agent's own file in its Lab folder — verify: `test -f "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/diary/entries.jsonl"` passes and its one line carries `"agent": "lab-1-dev"` and `"kind": "diary.journal"`  
**And** the Memory is the Lab Agent's own file in its Lab folder — verify: `test -f "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/memory/entries.jsonl"` passes and its one line carries `"topic": "test database"`  
**And** no file was written under the shared folder of that id — verify: `find "$FACTORY_HOME/gate/state/.factory/agents" -path "*lab-1-dev*"` prints nothing  
**And** the list reads the same file back — verify: `tc-2204-list.json` holds one entry with topic `test database` and `exit=0`  

**Cleanup**:
```bash
rm -rf "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev"
rmdir "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents" "$FACTORY_HOME/gate/state/.factory/labs/lab-1" 2>/dev/null
```
