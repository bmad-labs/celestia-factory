# TC-2.4-01: `handover write` appends one note for each scope, and a broken scope is refused

Proves Story 2.4 acceptance criterion 1 on a real runner: an Agent's `celestia handover write` appends one
`handover.written` record to its own `<agent-dir>/handover/notes.jsonl`, stamped with its bound fixed id, for
`scope` `epic`, `story` and `checkpoint`; an unknown scope, an `epic` note without `work_unit` and a `story`
note without `story_id` are refused with `CF101` and write nothing.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-11`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-24/home`, served by the real
`runner_app.py` (`--repo cfuat/uat24`), and the real `celestia` CLI at `$FACTORY_HOME/bin/celestia`. The shell
registers itself as `po` in `registry/sessions.json`, so the runner binds the caller by its process tree (AD-2).

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] No `handover` file exists yet (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl"`)

---

### TC-2.4-01: Three scopes, one bound id, three refusals

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.handover.write.md`; `02-factory-records/handover.written.md`; `README.md` D25 (`<agent-dir>`); `ARCHITECTURE-SPINE.md` AD-2

**Given** no session named `po` is registered yet  
**When** a shell registers itself as `po` and writes three notes, repeats the first, then sends three bad ones  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2401-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  C="$FACTORY_HOME/bin/celestia"
  "$C" handover write > "$RUN_DIR/evidence/tc-2401-epic.json" 2>&1 <<JSON
{"request_id": "po:handover:epic-2", "scope": "epic", "work_unit": "epic-2", "text": "## Next start\n- Story 2.5"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2401-epic.json"
  "$C" handover write > "$RUN_DIR/evidence/tc-2401-epic-repeat.json" 2>&1 <<JSON
{"request_id": "po:handover:epic-2", "scope": "epic", "work_unit": "epic-2", "text": "## Next start\n- Story 2.5"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2401-epic-repeat.json"
  "$C" handover write --request-id po:handover:2-4 --scope story --story-id 2-4 \
    --text "Story 2-4 is in review; next Story reuses the boot read." \
    > "$RUN_DIR/evidence/tc-2401-story.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2401-story.json"
  "$C" handover write --request-id po:checkpoint:0001 --scope checkpoint \
    --text "## Doing\n- merging 2-4" > "$RUN_DIR/evidence/tc-2401-checkpoint.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2401-checkpoint.json"
  "$C" handover write --request-id po:handover:bad-scope --scope chapter --text "A note." \
    > "$RUN_DIR/evidence/tc-2401-bad-scope.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2401-bad-scope.json"
  "$C" handover write --request-id po:handover:no-unit --scope epic --text "A note." \
    > "$RUN_DIR/evidence/tc-2401-no-unit.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2401-no-unit.json"
  "$C" handover write --request-id po:handover:no-story --scope story --text "A note." \
    > "$RUN_DIR/evidence/tc-2401-no-story.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2401-no-story.json"
  cp "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl" \
    "$RUN_DIR/evidence/tc-2401-po-handover.jsonl"
'  
**Then** each good call answers `record_id` and exits 0 — verify: `head -1` of the `epic`, `story` and `checkpoint` evidence carries `"status": "ok", "code": "CF000"` and a `record_id`, and `tail -1` prints `exit=0`  
**And** the repeat of the epic request answers the first id — verify: `head -1 "$RUN_DIR/evidence/tc-2401-epic-repeat.json"` carries the same `record_id` as the first call, and `tail -1` prints `exit=0`  
**And** the file holds exactly three lines, one per scope, all stamped `po` — verify: `awk '{print $1, $2}'` over `evidence/tc-2401-po-handover.jsonl` lists `handover.written epic`, `handover.written story`, `handover.written checkpoint`, and every line's `"agent"` is `"po"`  
**And** the story note carries `story_id` and the checkpoint carries neither `work_unit` nor `story_id` — verify: the second line holds `"story_id":"2-4"`, the third holds no `work_unit`  
**And** an unknown scope answers `CF101` and exits 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2401-bad-scope.json"` carries `"code": "CF101"` naming `scope`, `tail -1` prints `exit=2`  
**And** an epic note without `work_unit` answers `CF101` naming `work_unit`, a story note without `story_id` answers `CF101` naming `story_id` — verify: each `head -1` carries its field name and `tail -1` prints `exit=2`  
**And** the three refusals wrote nothing — verify: the file still holds three lines

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2401-agent-pid.txt"
```

## Observed (2026-11-01)

1. Three writes answered
   `{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id": …}}`, exit 0: the epic note
   `01a19465-7deb-751e-85cb-e4f6cff04a3c`, the story note `01a19465-7eab-73b9-9d21-071cc102eac4` and the
   checkpoint `01a19465-7f0a-71fd-99c0-0bd6e3f0dc94`. The repeat of the epic request answered the first
   `record_id` and added no line.
2. `agents/po/handover/notes.jsonl` held three lines: `handover.written` with `scope` `epic` (`work_unit`
   `epic-2`), `story` (`story_id` `2-4`) and `checkpoint` (no `work_unit`, no `story_id`); every line's
   `agent` is `po`.
3. `--scope chapter` answered `{"status": "invalid", "code": "CF101", "message": "scope: 'chapter' is not one
   of ['epic', 'story', 'checkpoint']; fix the named field and call again"}`, exit 2. An `epic` note without
   `--work-unit` answered `"'work_unit' is a required property"` and a `story` note without `--story-id`
   answered `"'story_id' is a required property"`, both `CF101`, exit 2, and neither wrote a line.
4. The flag form passes its text as typed: `--text "## Doing\n- merging 2-4"` stored a literal `\n`, because
   the shell does not expand it. A note with real line breaks goes in as JSON on stdin, the way the first
   two calls did.
