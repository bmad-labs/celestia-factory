# TC-2.5-08: `PreCompact` counts a planned versus an unplanned compaction, and the restore names the checkpoint

Proves Story 2.5 acceptance criterion 8 on the real hook and the real runner: a `manual` report is planned
only when the runner had sent `/compact` with a checkpoint in hand; a `manual` report with no checkpoint
step, and any `auto` report, add one to `compactions_unplanned`. The `SessionStart` report with source
`compact`, planned or not, names the latest checkpoint in the restore message.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01, the private pane of
TC-2.5-04, and the runner's real `$FACTORY_HOME/bin/celestia-hook pre-compact` and `session-start`. The
hook answers `watchPaths` and reports through the socket; the runner binds the hook to the case's shell by
its process tree, so each case shell registers itself first.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock`
- [ ] `po` is registered in the current shell (the case registers itself)
- [ ] At least one `handover.written` with `scope: checkpoint` is on disk (verify: `grep -c '"scope":"checkpoint"' "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl"` prints a number above `0`)

---

### TC-2.5-08: Two counts and the restore that names the checkpoint

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Unplanned compactions"; `01-project-structure/modules.md` `CountCompactionUseCase`, `RegisterSessionStartUseCase`; `05-claude-code-integration/hooks.md` `PreCompact`, `SessionStart`

**Given** a `po` session registered `idle` with a state at `normal` (no checkpoint step), and then at `compact-sent` with a checkpoint  
**When** the real `PreCompact` hook reports `trigger: manual` in each state, and then the real `SessionStart` hook reports source `compact` from a `normal` state  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z
  session=$(python3 "$RUN_DIR/session-id.py" po)
  printf "%s" "{\"session_id\": \"$session\", \"cwd\": \"/tmp/cfuat-25/home/work\", \"hook_event_name\": \"PreCompact\", \"trigger\": \"manual\"}" > "$RUN_DIR/evidence/tc-2508-pre.json"
  python3 "$RUN_DIR/seed-state.py" "$session" normal 0 > "$RUN_DIR/evidence/tc-2508-seeded-a.json"
  "$FACTORY_HOME/bin/celestia-hook" pre-compact < "$RUN_DIR/evidence/tc-2508-pre.json" > /dev/null
  python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print([(e[\"compactions\"], e[\"compactions_unplanned\"]) for e in d[\"sessions\"] if e[\"agent_id\"]==\"po\"][0])" "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-2508-counts-a.txt"
  latest=$(python3 -c "import json,sys; lines=[json.loads(l) for l in open(sys.argv[1])]; print([r for r in lines if r[\"scope\"]==\"checkpoint\"][-1][\"id\"])" "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl")
  python3 "$RUN_DIR/seed-state.py" "$session" compact-sent 0 "$latest" > "$RUN_DIR/evidence/tc-2508-seeded-b.json"
  "$FACTORY_HOME/bin/celestia-hook" pre-compact < "$RUN_DIR/evidence/tc-2508-pre.json" > /dev/null
  python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print([(e[\"compactions\"], e[\"compactions_unplanned\"]) for e in d[\"sessions\"] if e[\"agent_id\"]==\"po\"][0])" "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-2508-counts-b.txt"
  printf "%s" "{\"session_id\": \"$session\", \"cwd\": \"/tmp/cfuat-25/home/work\", \"hook_event_name\": \"SessionStart\", \"source\": \"compact\"}" > "$RUN_DIR/evidence/tc-2508-start.json"
  python3 "$RUN_DIR/seed-state.py" "$session" normal 0
  rm -f "$FACTORY_HOME/registry/doorbell/po.bell"
  "$FACTORY_HOME/bin/celestia-hook" session-start < "$RUN_DIR/evidence/tc-2508-start.json" > "$RUN_DIR/evidence/tc-2508-start-answer.json"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2508-state-restore-d.json"
  for i in 1 2 3 4 5 6; do
    sleep 5
    test -f "$FACTORY_HOME/registry/doorbell/po.bell" && cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-2508-bell-d.txt" && break
  done
'  
**Then** the manual report with no checkpoint step counts one compaction and one unplanned — verify: `cat "$RUN_DIR/evidence/tc-2508-counts-a.txt"` prints `(1, 1)`  
**And** the manual report at `compact-sent` with a checkpoint counts a second compaction and no new unplanned — verify: `cat "$RUN_DIR/evidence/tc-2508-counts-b.txt"` prints `(2, 1)`  
**And** the `SessionStart` report moves the step to `restore-sent` and names the latest checkpoint — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d['phase'], d['last_checkpoint_id'])" "$RUN_DIR/evidence/tc-2508-state-restore-d.json"` prints `restore-sent <id>`  
**And** the restore message names that checkpoint even though no planned step preceded it — verify: `cat "$RUN_DIR/evidence/tc-2508-bell-d.txt"` carries `read checkpoint <id>` with the same id  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json" "$FACTORY_HOME/registry/doorbell/po.bell"
```

## Observed (2026-11-01)

1. With the state at `normal`, the manual `PreCompact` took the counts from `(0, 0)` to `(1, 1)`.
2. With the state at `compact-sent` and a checkpoint id, the next manual report took them to `(2, 1)`.
3. A `normal` state plus the real `SessionStart` `compact` report gave `restore-sent` with the latest
   checkpoint id, and the bell carried the restore message with that id: an unplanned compaction restores
   from the latest checkpoint when one exists.
