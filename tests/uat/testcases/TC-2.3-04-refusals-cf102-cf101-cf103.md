# TC-2.3-04: A name that names no file is `CF102`, a bad name is `CF101`, a holdout is `CF103`

Proves Story 2.3 acceptance criterion 1's refusals and criterion 3 on a real runner: a record name whose
file needs a field answers `CF102`, a name outside the canon catalog is refused by the command schema, and a
holdout path is refused before any read.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-09`).

**Host / environment**: the scratch Factory home of TC-2.3-01, and the real `celestia` CLI started from a
shell registered as `po`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)

---

### TC-2.3-04: Four refusals, and no file read for the holdout

**Priority**: High
**Design Ref**: `01-project-structure/error-codes.md` `CF101`, `CF102`, `CF103`; `03-ingress-api/rpc/agent.records.tail.md` "Errors"; `03-ingress-api/agent-commands.md` "Holdouts"; `ARCHITECTURE-SPINE.md` AD-10

**Given** no session named `po` is registered yet  
**When** a shell registers itself as `po` and runs five commands  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2304-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" records tail --record run-state \
    > "$RUN_DIR/evidence/tc-2304-cf102.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2304-cf102.json"
  "$FACTORY_HOME/bin/celestia" records tail --record nope \
    > "$RUN_DIR/evidence/tc-2304-cf101-name.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2304-cf101-name.json"
  "$FACTORY_HOME/bin/celestia" records show \
    --path ".ai-aftifacts/planning-artifacts/holdouts/HS-07.md" \
    > "$RUN_DIR/evidence/tc-2304-cf103-path.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2304-cf103-path.json"
  "$FACTORY_HOME/bin/celestia" records search --record help \
    --query "the answer is in planning-artifacts/holdouts/HS-07.md" \
    > "$RUN_DIR/evidence/tc-2304-cf103-query.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2304-cf103-query.json"
  "$FACTORY_HOME/bin/celestia" records show --path agents/po/diary/entries.jsonl \
    > "$RUN_DIR/evidence/tc-2304-cf101-log.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2304-cf101-log.json"
'
```  
**Then** a story record without a story is refused `CF102` naming the field and exits 2 — verify: `head -1  
"$RUN_DIR/evidence/tc-2304-cf102.json"` prints `{"status": "invalid", "code": "CF102", "message": "run-state: no
record file without story_id; give story_id and call again"}`  
**And** a name outside the canon catalog is refused `CF101` naming `record` and exits 2 — verify: `head -1  
"$RUN_DIR/evidence/tc-2304-cf101-name.json"` starts `{"status": "invalid", "code": "CF101", "message": "record:
'nope' is not one of` and lists all 21 names  
**And** a holdout path is refused `CF103` and exits 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2304-cf103-path.json"`  
prints `{"status": "refused", "code": "CF103", "message": "Holdout files are not served by Factory commands"}`  
**And** a holdout path inside the search text is refused `CF103` too — verify: `head -1  
"$RUN_DIR/evidence/tc-2304-cf103-query.json"` prints the same line  
**And** a log path is refused `CF101` as no snapshot, so `show` cannot read a whole log — verify: `head -1  
"$RUN_DIR/evidence/tc-2304-cf101-log.json"` carries `"code": "CF101"` and `a snapshot path is a .json or .md file
inside .factory/, outside archive/`

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2304-agent-pid.txt"
```
