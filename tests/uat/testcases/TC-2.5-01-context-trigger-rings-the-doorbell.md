# TC-2.5-01: The context trigger rings the checkpoint doorbell and starts the wait

Proves Story 2.5 acceptance criterion 1 for the `active_compact_at` trigger on a real runner: an idle
session whose meter reading passes `active_compact_at` × `autocompact_window` is rung once with
`compaction.md`'s checkpoint doorbell, and `meter/<session_id>.state.json` moves to
`checkpoint-requested` so the wait survives the next tick and a runner restart.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-25/home`, served by the real `runner_app.py`
from a scratch copy of `runtime/` whose `config/` holds a filled `factory.toml` and the python preset,
and whose `AppTokenOnFirstUse` answers a stand-in token, so no keychain is touched. A stand-in `claude`
at `/tmp/cfuat-25/tools/claude/2.1.308/claude` answers `--version` and `agents --json` from the registry
(all live pids `idle` unless `registry/uat-status.json` says `busy`), so the tick keeps the session and a
wake passes its gate. The case's shell registers itself in `registry/sessions.json` with
`write-session.py`, so the runner binds the caller by its process tree (AD-2). No GitHub, no product repo,
no Claude Code turn.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] No `po` session is registered yet (verify: `python3 -c "import json,sys; print([e['agent_id'] for e in json.load(open(sys.argv[1]))['sessions']])" "$FACTORY_HOME/registry/sessions.json"` does not list `po`)
- [ ] The bell of `po` is absent (verify: `test ! -e "$FACTORY_HOME/registry/doorbell/po.bell"`)

---

### TC-2.5-01: One doorbell and a `checkpoint-requested` step

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" step 1 and "What the Agent sees"; `05-claude-code-integration/compaction-state.schema.json`; `01-project-structure/modules.md` `CompactSessionUseCase`

**Given** a `po` session registered `idle` with a Profile of `autocompact_window` 500,000 and `active_compact_at` 0.80, and no compaction state yet  
**When** its meter reading reports 425,000 context tokens on the next tick  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 @1
  session=$(python3 "$RUN_DIR/session-id.py" po)
  echo "$session" > "$RUN_DIR/evidence/tc-2501-session.txt"
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 425000
  sleep 15
  cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-2501-bell.txt"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2501-state.json"
'  
**Then** the bell of `po` holds one line, the exact checkpoint doorbell — verify: `cat "$RUN_DIR/evidence/tc-2501-bell.txt"` prints ``[factory-wake id=w-1] Your context is near its compaction point. Save a state checkpoint with `celestia handover write --scope checkpoint`, then stop. Do not reply to this message.``  
**And** `meter/<session_id>.state.json` names `checkpoint-requested`, `context_pct` 85.0 and `checkpoint_due` false — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d['phase'], d['context_pct'], d['checkpoint_due'])" "$RUN_DIR/evidence/tc-2501-state.json"` prints `checkpoint-requested 85.0 False`  
**And** the state names no checkpoint yet — verify: `grep -c last_checkpoint_id "$RUN_DIR/evidence/tc-2501-state.json"` prints `0`  
**And** no compaction was planned: nothing was typed and no health problem was opened for the session — verify: `test ! -s "$RUN_DIR/evidence/typed.txt"; echo $?` prints `0`, and the health file has no `compaction:po` key  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/$(cat "$RUN_DIR/evidence/tc-2501-session.txt").state.json" \
      "$FACTORY_HOME/registry/doorbell/po.bell"
```

## Observed (2026-11-01)

1. The bell held exactly one line, the checkpoint doorbell with wake id `w-1`.
2. The state file held `session_id`, `context_pct` 85.0, `phase: checkpoint-requested`, `checkpoint_due:
   false` and `written_at`, and no `last_checkpoint_id`.
3. Nothing was typed, and the health file held no `compaction:po` problem: the runner waits for the
   checkpoint instead of compacting.
