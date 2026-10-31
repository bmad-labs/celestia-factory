# TC-1.12-02: `SessionStart` saves the socket and answers the bell path

Proves Story 1.12: the `SessionStart` hook reports the session to the runner, the runner saves the
messaging socket on the registry entry, and the hook answers the bell `watchPaths` that Claude Code
registers.

**Host / environment**: scratch Factory home under `$RUN_DIR/home`; the hook runs as a child of the
registered session's shell.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The registry entry for `$SESSION_ID` carries marker `n-uat` and no socket (verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"] if x["session_id"]==os.environ["SESSION_ID"]][0]; print(s["marker"], s.get("messaging_socket"))'` prints `n-uat None`)
- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-02: An allowed session is registered and watches its bell

**Priority**: High
**Design Ref**: `05-claude-code-integration/hooks.md` SessionStart; `05-claude-code-integration/hook-io.schema.json` `sessionStartAllow`; `06-data-modeling/registry-sessions.jsonc` `messaging_socket`

**Given** the session is registered with marker `n-uat` and the hook's parent shell is that session's pane — verify: `tmux -L celestia list-panes -t "$WINDOW_ID" -F '#{pane_pid}'` prints `$PANE_PID`  
**And** the hook reports the session id `$SESSION_ID` with source `startup` — verify: `cat "$RUN_DIR/evidence/tc-02-input.json"`  

**When** the hook runs inside the pane with the Factory environment and a messaging socket  
```bash
cat > "$RUN_DIR/evidence/tc-02-input.json" <<JSON
{"session_id": "$SESSION_ID", "cwd": "$RUN_DIR", "source": "startup"}
JSON
cat > "$RUN_DIR/tc-02.sh" <<'SH'
. "$RUN_DIR/harness.env"
FACTORY_SETTINGS_MARKER=n-uat FACTORY_AGENT_ID=po \
CLAUDE_CODE_MESSAGING_SOCKET=/tmp/uat-msg-48211.sock \
  "$FACTORY_HOME/bin/celestia-hook" session-start \
  < "$RUN_DIR/evidence/tc-02-input.json" \
  > "$RUN_DIR/evidence/tc-02.json" 2> "$RUN_DIR/evidence/tc-02.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-02.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-02.sh" Enter
```

**Then** the hook exits 0 and answers the bell watch path — verify: `cat "$RUN_DIR/evidence/tc-02.exit"` prints `exit=0`, and `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["hookSpecificOutput"])' "$RUN_DIR/evidence/tc-02.json"` prints `{'hookEventName': 'SessionStart', 'watchPaths': ['<FACTORY_HOME>/registry/doorbell/po.bell']}`  
**And** nothing is printed on stderr — verify: `test -s "$RUN_DIR/evidence/tc-02.err"; echo $?` prints `1`  
**And** the registry entry now holds the socket — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"] if x["session_id"]==os.environ["SESSION_ID"]][0]; print(s["messaging_socket"])'` prints `/tmp/uat-msg-48211.sock`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-02.sh"
```

---

### TC-1.12-02b: A wrong marker ends the session

**Priority**: High
**Design Ref**: `05-claude-code-integration/hooks.md` SessionStart answer; `ARCHITECTURE-SPINE.md` AD-2

**Given** the session is registered with marker `n-uat` — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"] if x["session_id"]==os.environ["SESSION_ID"]][0]; print(s["marker"])'` prints `n-uat`  
**And** the hook runs with marker `n-other` — verify: the script below sets it  

**When** the hook runs inside the pane with a marker the entry does not hold  
```bash
cat > "$RUN_DIR/tc-02b.sh" <<'SH'
. "$RUN_DIR/harness.env"
FACTORY_SETTINGS_MARKER=n-other FACTORY_AGENT_ID=po \
  "$FACTORY_HOME/bin/celestia-hook" session-start \
  < "$RUN_DIR/evidence/tc-02-input.json" \
  > "$RUN_DIR/evidence/tc-02b.json" 2> "$RUN_DIR/evidence/tc-02b.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-02b.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-02b.sh" Enter
```

**Then** the hook exits 0 and ends the session with `CF207` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["continue"], d["stopReason"].split()[0])' "$RUN_DIR/evidence/tc-02b.json"` prints `False CF207`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-02b.sh" "$RUN_DIR/evidence/tc-02-input.json"
```
