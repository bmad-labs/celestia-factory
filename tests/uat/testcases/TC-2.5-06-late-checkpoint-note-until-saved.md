# TC-2.5-06: A busy session past the late share is told a checkpoint is due, until it saves one

Proves Story 2.5 acceptance criterion 7 on a real runner and a real hook: a busy session past
`late_checkpoint_at` with no checkpoint gets `checkpoint_due: true` in `meter/<session_id>.state.json`,
the `PostToolUse` hook answers the design's "checkpoint due" note with `additionalContext` after every tool
call, and the next checkpoint clears the flag so the note stops.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01; the stand-in reports
`po` as `busy` from `registry/uat-status.json` for this case. The hook is the runner's real
`$FACTORY_HOME/bin/celestia-hook post-tool-use`, which only reads the state file.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock`
- [ ] `$FACTORY_HOME/bin/celestia-hook` exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] `registry/uat-status.json` is `{}` before the case (verify: `cat "$FACTORY_HOME/registry/uat-status.json"` prints `{}`)

---

### TC-2.5-06: The flag, the note, and the quiet hook

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" (busy past `late_checkpoint_at`) and "What the Agent sees"; `05-claude-code-integration/hooks.md` `PostToolUse`; `05-claude-code-integration/compaction-state.schema.json` `checkpoint_due`

**Given** a `po` session registered `busy` with a meter reading of 460,000 tokens (92 % of 500,000), the last checkpoint already consumed, and no newer checkpoint  
**When** the tick runs, the `PostToolUse` hook fires, the Agent writes a checkpoint with the real command, and the hook fires again  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida busy 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z
  session=$(python3 "$RUN_DIR/session-id.py" po)
  echo "{\"po\": \"busy\"}" > "$FACTORY_HOME/registry/uat-status.json"
  latest=$(python3 -c "import json,sys; lines=[json.loads(l) for l in open(sys.argv[1])]; print([r for r in lines if r[\"scope\"]==\"checkpoint\"][-1][\"id\"])" "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl")
  python3 "$RUN_DIR/write-meter.py" "$session" 4.60 460000
  python3 "$RUN_DIR/seed-state.py" "$session" normal 0 "$latest" "" false 92.0
  sleep 9
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2506-state-due.json"
  printf "%s" "{\"session_id\": \"$session\", \"cwd\": \"/tmp/cfuat-25/home/work\", \"hook_event_name\": \"PostToolUse\", \"tool_name\": \"Read\", \"tool_input\": {\"file_path\": \"README.md\"}}" > "$RUN_DIR/evidence/tc-2506-hook-input.json"
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use < "$RUN_DIR/evidence/tc-2506-hook-input.json" > "$RUN_DIR/evidence/tc-2506-hook-note.json"
  "$FACTORY_HOME/bin/celestia" handover write --request-id po:checkpoint:uat-8 --scope checkpoint --text "## Doing
- the checkpoint that clears the note" > "$RUN_DIR/evidence/tc-2506-saved.json"
  sleep 9
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2506-state-cleared.json"
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use < "$RUN_DIR/evidence/tc-2506-hook-input.json" > "$RUN_DIR/evidence/tc-2506-hook-quiet.txt"
  echo "{}" > "$FACTORY_HOME/registry/uat-status.json"
'  
**Then** the state says a checkpoint is due — verify: `python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['checkpoint_due'])" "$RUN_DIR/evidence/tc-2506-state-due.json"` prints `True`  
**And** the hook answers the exact note, as `additionalContext` of a `PostToolUse` — verify: `cat "$RUN_DIR/evidence/tc-2506-hook-note.json"` prints `{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "Context is at 92 % of its compaction point and no state checkpoint exists yet. The checkpoint command is celestia handover write --scope checkpoint."}}`  
**And** the checkpoint clears the flag — verify: `python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['checkpoint_due'])" "$RUN_DIR/evidence/tc-2506-state-cleared.json"` prints `False`  
**And** the hook answers nothing after that — verify: `test ! -s "$RUN_DIR/evidence/tc-2506-hook-quiet.txt"; echo $?` prints `0`  

**Cleanup**:
```bash
echo "{}" > "$FACTORY_HOME/registry/uat-status.json"
rm -f "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json"
```

## Observed (2026-11-01)

1. The state held `checkpoint_due: true` with `context_pct` 92.0 while `po` was `busy`.
2. The hook exited 0 and printed the note with `92 %`, byte for byte the design's text, in
   `hookSpecificOutput.additionalContext`.
3. After `celestia handover write --scope checkpoint` the next tick wrote `checkpoint_due: false`, and the
   same hook input then printed nothing (0 bytes).
