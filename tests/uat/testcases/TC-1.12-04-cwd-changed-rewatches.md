# TC-1.12-04: `CwdChanged` re-registers the bell watch

Proves Story 1.12: a cwd change replaces Claude Code's watch list, so the hook answers the bell path again
for the session's own Agent.

**Host / environment**: scratch Factory home under `$RUN_DIR/home`; the hook runs as a child of the
registered session's shell.

## Preconditions

- [ ] The registry entry for `$SESSION_ID` is Agent `po` (verify: `grep -o '"agent_id": *"po"' "$FACTORY_HOME/registry/sessions.json"` prints one match)
- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-04: The answer names the Agent's bell

**Priority**: High
**Design Ref**: `05-claude-code-integration/hooks.md` CwdChanged; `hook-io.schema.json` `cwdChanged`; `05-claude-code-integration/wake.md` step 2

**Given** the session is registered as Agent `po` — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"] if x["session_id"]==os.environ["SESSION_ID"]][0]; print(s["agent_id"])'` prints `po`  
**And** the hook input names this session with a new cwd — verify: `cat "$RUN_DIR/evidence/tc-04-input.json"`  

**When** the hook runs after the working directory changes  
```bash
printf '{"session_id": "%s", "cwd": "%s/src", "hook_event_name": "CwdChanged"}' \
  "$SESSION_ID" "$RUN_DIR" > "$RUN_DIR/evidence/tc-04-input.json"
cat > "$RUN_DIR/tc-04.sh" <<'SH'
. "$RUN_DIR/harness.env"
"$FACTORY_HOME/bin/celestia-hook" cwd-changed \
  < "$RUN_DIR/evidence/tc-04-input.json" \
  > "$RUN_DIR/evidence/tc-04.json" 2> "$RUN_DIR/evidence/tc-04.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-04.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-04.sh" Enter
```

**Then** the hook exits 0 — verify: `cat "$RUN_DIR/evidence/tc-04.exit"` prints `exit=0`  
**And** the answer carries `CwdChanged` and the Agent's bell — verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["hookSpecificOutput"])' "$RUN_DIR/evidence/tc-04.json"` prints `{'hookEventName': 'CwdChanged', 'watchPaths': ['<FACTORY_HOME>/registry/doorbell/po.bell']}`  
**And** nothing is printed on stderr — verify: `test -s "$RUN_DIR/evidence/tc-04.err"; echo $?` prints `1`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-04.sh"
```

---

### TC-1.12-04b: An unknown session gets no watch

**Priority**: Medium
**Design Ref**: `modules/guarding/usecases/watch_doorbell_usecase.py`; `05-claude-code-integration/hooks.md`

**Given** no registry entry holds the session id `00000000-0000-4000-8000-000000000000` — verify: `grep -c '00000000-0000-4000-8000-000000000000' "$FACTORY_HOME/registry/sessions.json" || true` prints `0`  

**When** the hook runs with that session id  
```bash
printf '{"session_id": "00000000-0000-4000-8000-000000000000", "cwd": "%s", "hook_event_name": "CwdChanged"}' \
  "$RUN_DIR" > "$RUN_DIR/evidence/tc-04b-input.json"
cat > "$RUN_DIR/tc-04b.sh" <<'SH'
. "$RUN_DIR/harness.env"
"$FACTORY_HOME/bin/celestia-hook" cwd-changed \
  < "$RUN_DIR/evidence/tc-04b-input.json" \
  > "$RUN_DIR/evidence/tc-04b.out" 2> "$RUN_DIR/evidence/tc-04b.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-04b.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-04b.sh" Enter
```

**Then** the hook exits 0 and prints nothing — verify: `cat "$RUN_DIR/evidence/tc-04b.exit"` prints `exit=0`, and `test -s "$RUN_DIR/evidence/tc-04b.out"; echo $?` prints `1`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-04b.sh"
```
