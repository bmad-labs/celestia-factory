# TC-2.5-02: No checkpoint rings once more, then opens a health problem and no compaction

Proves Story 2.5 acceptance criterion 2 on a real runner: a session in `checkpoint-requested` whose
`checkpoint_wait_min` passes with no `handover.written` (`scope: checkpoint`) is rung once more, and when
that second wait passes too the runner records one `compaction:<agent>` health problem and never sends
`/compact`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01. The Profile carries
`checkpoint_wait_min = 1` so the two waits are one minute each; the state is seeded 54 s into the first
wait with `seed-state.py`, so the case needs about 90 s, not 20 minutes. The bell is emptied before the
case so its lines are the case's own.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock`
- [ ] No `compaction:po` problem is open (verify: `! grep -q 'compaction:po' "$FACTORY_HOME/registry/health.json"`)
- [ ] The bell of `po` is absent (verify: `test ! -e "$FACTORY_HOME/registry/doorbell/po.bell"`)

---

### TC-2.5-02: A second doorbell, then one problem

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" step 1 (`No record → one more doorbell; then a health.digest problem; no compaction`); `05-claude-code-integration/wake.md` "The same path carries the checkpoint doorbell"

**Given** a `po` session registered `idle` with `checkpoint_wait_min` 1, a meter reading of 425,000 tokens and a state at `checkpoint-requested` 54 s old with no checkpoint record  
**When** the real `tick` runs twice: once past the first wait, once past the second  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 1 @1
  session=$(python3 "$RUN_DIR/session-id.py" po)
  echo "$session" > "$RUN_DIR/evidence/tc-2502-session.txt"
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 425000
  python3 "$RUN_DIR/seed-state.py" "$session" checkpoint-requested 0.9 > "$RUN_DIR/evidence/tc-2502-seeded.json"
  rm -f "$FACTORY_HOME/registry/doorbell/po.bell"
  sleep 14
  cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-2502-bell-after-seconds.txt"
  sleep 70
  cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-2502-bell-after-waits.txt"
  cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-2502-health.json"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2502-state.json"
'  
**Then** the bell holds exactly one more doorbell after the first wait — verify: `wc -l < "$RUN_DIR/evidence/tc-2502-bell-after-seconds.txt"` prints `1`  
**And** no third doorbell follows after both waits — verify: `wc -l < "$RUN_DIR/evidence/tc-2502-bell-after-waits.txt"` prints `1`  
**And** one health problem names the session, the two waits in minutes and that it was not compacted — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print([(p['key'], 'within 2 minutes' in p['message'], 'did not compact it' in p['message']) for p in d['problems'] if p['key'] == 'compaction:po'])" "$RUN_DIR/evidence/tc-2502-health.json"` prints `[('compaction:po', True, True)]`  
**And** the step stays at `checkpoint-requested` and nothing was compacted — verify: `python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['phase'])" "$RUN_DIR/evidence/tc-2502-state.json"` prints `checkpoint-requested`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/$(cat "$RUN_DIR/evidence/tc-2502-session.txt").state.json" \
      "$FACTORY_HOME/registry/doorbell/po.bell"
python3 - "$FACTORY_HOME/registry/health.json" <<'PY'
import json, sys
path = sys.argv[1]
document = json.load(open(path))
document["problems"] = [p for p in document["problems"] if p["key"] != "compaction:po"]
open(path, "w").write(json.dumps(document, indent=2) + "\n")
PY
```

## Observed (2026-11-01)

1. After 14 s the bell held one line, `[factory-wake id=w-2]` and the same checkpoint text: the runner had
   rung once more when the first `checkpoint_wait_min` passed.
2. After another 70 s the bell still held that one line, so the runner never rang a third time.
3. The health file held `compaction:po`, `po wrote no state checkpoint within 2 minutes; the runner did
   not compact it` (two waits of `checkpoint_wait_min` 1), and the state stayed `checkpoint-requested` with
   its original `written_at`.
