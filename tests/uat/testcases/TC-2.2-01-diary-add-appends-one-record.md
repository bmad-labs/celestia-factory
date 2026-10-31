# TC-2.2-01: `celestia diary add` writes one `diary.*` record to the caller's own file, and a decision needs a reason

Proves Story 2.2 acceptance criterion 1 on a real runner: an Agent adds a journal step, a decision and a
lesson, each as one record of its own Diary, stamped with its bound fixed id; a decision without a reason
is refused with `CF101` and writes nothing.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-10`).

**Host / environment**: a scratch Factory home at `/tmp/cfuat-22/home`, served by the real
`runner_app.py` (`--repo cfuat/uat22`), the real `celestia` CLI shim at `$FACTORY_HOME/bin/celestia`, and a
shell registered as `po` in `registry/sessions.json`, so the CLI's process tree binds to that session. The
config is deliberately missing, so the runner serves the socket with health problem `config` and publishes
nothing.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The registry helper exists (verify: `test -f "$RUN_DIR/write-session.py"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] No session named `po` is registered yet, and `agents/po/diary/entries.jsonl` does not exist

---

### TC-2.2-01: Three entries appended, one refused

**Priority**: Critical
**Design Ref**: `02-factory-records/diary.journal.md`, `diary.decision.md`, `diary.lesson.md`; `03-ingress-api/rpc/agent.diary.add.md`; `01-project-structure/modules.md` `memory`; `ARCHITECTURE-SPINE.md` AD-2 (bound id)

**Given** no session named `po` is registered yet  
**When** a shell registers itself as `po` and runs the four diary calls  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" diary add --request-id "po:diary:0001" --entry journal \
    --text "Story 2.2: read the Story and the memory design, then wrote the module." \
    > "$RUN_DIR/evidence/tc-2201-journal.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2201-journal.json"
  "$FACTORY_HOME/bin/celestia" diary add --request-id "po:diary:0002" --entry decision \
    --text "Keep the Diary in the memory module." --reason "The design puts every memory record there." \
    --story-id 2-2 > "$RUN_DIR/evidence/tc-2201-decision.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2201-decision.json"
  "$FACTORY_HOME/bin/celestia" diary add --request-id "po:diary:0003" --entry decision \
    --text "Skip the audit table." > "$RUN_DIR/evidence/tc-2201-no-reason.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2201-no-reason.json"
  "$FACTORY_HOME/bin/celestia" diary add --request-id "po:diary:0004" --entry lesson \
    --text "Read the schema before writing the fields." \
    --refs "[\"https://github.com/tannt/shop/pull/42\"]" \
    > "$RUN_DIR/evidence/tc-2201-lesson.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2201-lesson.json"
'
```  
**Then** each accepted call answers one record id, exit 0 — verify: `tc-2201-journal.json`, `tc-2201-decision.json` and `tc-2201-lesson.json` each start with `{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id": "` and end with `exit=0`  
**And** the three entries are the only lines of the caller's own Diary — verify: `wc -l < "$FACTORY_HOME/gate/state/.factory/agents/po/diary/entries.jsonl"` prints `3`  
**And** each line carries the kind of its entry and an `agent` of `po` — verify: the same file parsed as JSON prints the kinds `diary.journal`, `diary.decision`, `diary.lesson`, in that order, every `agent` equal to `po`  
**And** the decision carries its reason and Story, and the refused call wrote nothing — verify: the decision line holds `"reason": "The design puts every memory record there."` and `"story_id": "2-2"`, and no line holds `Skip the audit table.`  
**And** a decision without a reason is refused with `CF101`, naming `reason` — verify: `head -1 "$RUN_DIR/evidence/tc-2201-no-reason.json"` carries `"status": "invalid", "code": "CF101"` and `reason`, and `tail -1` prints `exit=2`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/agents/po/diary/entries.jsonl"
rmdir "$FACTORY_HOME/gate/state/.factory/agents/po/diary" 2>/dev/null
```
