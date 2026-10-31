# TC-2.2-02: `memory add` and `memory retire` append to the Agent's Memory; retiring never deletes

Proves Story 2.2 acceptance criterion 2 on a real runner: a note is appended, retiring it appends a second
record that names it, the note's own line stays, and retiring an id the log does not hold is still recorded.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-10`).

**Host / environment**: the scratch Factory home of TC-2.2-01 at `/tmp/cfuat-22/home`, served by the real
`runner_app.py` (`--repo cfuat/uat22`), the real `celestia` CLI shim, and a shell registered as `po`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The registry helper exists (verify: `test -f "$RUN_DIR/write-session.py"`)
- [ ] `agents/po/memory/entries.jsonl` does not exist

---

### TC-2.2-02: Two notes added, one retired, one unknown id retired

**Priority**: Critical
**Design Ref**: `02-factory-records/memory.added.md`, `memory.retired.md`; `03-ingress-api/rpc/agent.memory.add.md`, `agent.memory.retire.md`; `01-project-structure/modules.md` `memory`; PRD §3 Agent Memory

**Given** no session named `po` is registered yet  
**When** the shell registers itself as `po`, adds two notes and retires the first  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" memory add --request-id "po:memory:0001" --topic "error messages" \
    --text "Labs often return raw exception text to the UI; check every new error path." \
    > "$RUN_DIR/evidence/tc-2202-add-1.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2202-add-1.json"
  "$FACTORY_HOME/bin/celestia" memory add --request-id "po:memory:0002" --topic "boot order" \
    --text "Read the Handover Note before the Memory; the spine fixes that order." \
    > "$RUN_DIR/evidence/tc-2202-add-2.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2202-add-2.json"
  NOTE=$(head -1 "$RUN_DIR/evidence/tc-2202-add-1.json" \
    | python3 -c "import json,sys;print(json.load(sys.stdin)[\"data\"][\"record_id\"])")
  echo "$NOTE" > "$RUN_DIR/evidence/tc-2202-note-id.txt"
  "$FACTORY_HOME/bin/celestia" memory retire --request-id "po:memory:0009" --retires "$NOTE" \
    --reason "The quality contract now has a lint rule for raw exception text." \
    > "$RUN_DIR/evidence/tc-2202-retire.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2202-retire.json"
  "$FACTORY_HOME/bin/celestia" memory retire --request-id "po:memory:0010" \
    --retires "0199a6f0-9999-7000-8000-000000000999" --reason "Retired a note that is not in the log." \
    > "$RUN_DIR/evidence/tc-2202-retire-unknown.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2202-retire-unknown.json"
'
```  
**Then** both adds answer one `record_id` and exit 0 — verify: `tc-2202-add-1.json` and `tc-2202-add-2.json` each carry `"code": "CF000"` and a `data.record_id`, and `tail -1` prints `exit=0`  
**And** both retires are recorded, exit 0 — verify: `tc-2202-retire.json` and `tc-2202-retire-unknown.json` each carry `"code": "CF000"` and `exit=0`  
**And** the log holds two added notes then two retirements — verify: the kinds read back from `$FACTORY_HOME/gate/state/.factory/agents/po/memory/entries.jsonl` are `['memory.added', 'memory.added', 'memory.retired', 'memory.retired']`  
**And** retiring never deletes the note — verify: the first line's `id` equals `cat "$RUN_DIR/evidence/tc-2202-note-id.txt"` and its `topic` is still `error messages`  
**And** the retirement names the note and carries its reason — verify: the first `memory.retired` line holds the note id under `retires` and `"reason": "The quality contract now has a lint rule for raw exception text."`  
**And** the retirement of an unknown id is still written — verify: the second `memory.retired` line holds `"retires": "0199a6f0-9999-7000-8000-000000000999"`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/agents/po/memory/entries.jsonl"
rmdir "$FACTORY_HOME/gate/state/.factory/agents/po/memory" 2>/dev/null
```
