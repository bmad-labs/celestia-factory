# TC-1.12-03: `FileChanged` rings the doorbell

Proves Story 1.12 wake step 2: the bell file holds the exact doorbell line, and the `FileChanged` hook
answers exit 2 with that line on stderr so Claude Code delivers it to the session.

**Host / environment**: scratch Factory home under `$RUN_DIR/home`; the hook runs as a child of the
registered session's shell.

## Preconditions

- [ ] The registry entry for `$SESSION_ID` exists (verify: `grep -c "$SESSION_ID" "$FACTORY_HOME/registry/sessions.json"` prints `1`)
- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-03: The bell's last line is the answer

**Priority**: High
**Design Ref**: `05-claude-code-integration/wake.md` step 2; `hook-io.schema.json` FileChanged; `04-egress-api/tmux.md` doorbell

**Given** the Agent's bell holds one doorbell line — verify: `cat "$FACTORY_HOME/registry/doorbell/po.bell"`  
**And** the hook input names this session — verify: `cat "$RUN_DIR/evidence/tc-03-input.json"`  

**When** the hook runs after the bell changes  
```bash
mkdir -p "$FACTORY_HOME/registry/doorbell"
echo '[factory-wake id=w-uat] New work is waiting. Run `celestia inbox`. Do not reply to this message.' \
  > "$FACTORY_HOME/registry/doorbell/po.bell"
printf '{"session_id": "%s", "cwd": "%s", "hook_event_name": "FileChanged"}' \
  "$SESSION_ID" "$RUN_DIR" > "$RUN_DIR/evidence/tc-03-input.json"
cat > "$RUN_DIR/tc-03.sh" <<'SH'
. "$RUN_DIR/harness.env"
"$FACTORY_HOME/bin/celestia-hook" file-changed \
  < "$RUN_DIR/evidence/tc-03-input.json" \
  > "$RUN_DIR/evidence/tc-03.out" 2> "$RUN_DIR/evidence/tc-03.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-03.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-03.sh" Enter
```

**Then** the hook exits 2 — verify: `cat "$RUN_DIR/evidence/tc-03.exit"` prints `exit=2`  
**And** stderr is exactly the doorbell line — verify: `cat "$RUN_DIR/evidence/tc-03.err"` prints `[factory-wake id=w-uat] New work is waiting. Run \`celestia inbox\`. Do not reply to this message.`  
**And** stdout is empty, so Claude Code reads the line and no JSON — verify: `test -s "$RUN_DIR/evidence/tc-03.out"; echo $?` prints `1`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-03.sh"
```

---

### TC-1.12-03b: A bell with other text stays silent

**Priority**: Medium
**Design Ref**: `shared/domain/rules/doorbell.py` `is_line`; `05-claude-code-integration/wake.md` step 2

**Given** the Agent's bell holds text that is not a Factory wake — verify: `cat "$FACTORY_HOME/registry/doorbell/po.bell"`  
**And** the hook input names this session — verify: `cat "$RUN_DIR/evidence/tc-03-input.json"`  

**When** the hook runs after the bell changes  
```bash
echo 'a note the Agent wrote' > "$FACTORY_HOME/registry/doorbell/po.bell"
cat > "$RUN_DIR/tc-03b.sh" <<'SH'
. "$RUN_DIR/harness.env"
"$FACTORY_HOME/bin/celestia-hook" file-changed \
  < "$RUN_DIR/evidence/tc-03-input.json" \
  > "$RUN_DIR/evidence/tc-03b.out" 2> "$RUN_DIR/evidence/tc-03b.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-03b.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-03b.sh" Enter
```

**Then** the hook exits 0 and prints nothing — verify: `cat "$RUN_DIR/evidence/tc-03b.exit"` prints `exit=0`, and `test -s "$RUN_DIR/evidence/tc-03b.out"; echo $?` prints `1`, and `test -s "$RUN_DIR/evidence/tc-03b.err"; echo $?` prints `1`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-03b.sh"
```
