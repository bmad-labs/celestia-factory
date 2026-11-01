# TC-2.5-09: The restore is sent once more after five minutes, then a health problem

Proves Story 2.5 acceptance criterion 4, second half: when no `celestia records show` of the checkpoint is
seen within five minutes, the runner sends the restore message once more, and after the second window it
records one `compaction:<agent>` health problem and returns the step to `normal`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the real `CompactSessionUseCase`, `JsonCompactionStateRepository`,
`JsonRegistryRepository`, `JsonlRecordRepository`, `FileMeterRepository` and `JsonHealthProblemRepository`
against the same scratch home, driven by `drive-restore.py`. Its clock is a stand-in the script moves 301 s
at a time, so two five-minute windows pass in a second; its wake bus records the line instead of sending
it, because the wake path itself is proven by TC-2.5-04 and TC-2.5-05 on the real runner. No Claude Code
turn runs.

## Preconditions

- [ ] `po` is registered with a Profile (verify: the case registers it)
- [ ] A checkpoint note is on disk (verify: `grep -c '"scope":"checkpoint"' "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl"` prints a number above `0`)
- [ ] No `compaction:po` problem is open (verify: `! grep -q 'compaction:po' "$FACTORY_HOME/registry/health.json"`)

---

### TC-2.5-09: Two messages, five minutes apart, then one problem

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" step 4 (`not seen within 5 min → one more restore message; then a health.digest problem`); `01-project-structure/modules.md` `CompactSessionUseCase`

**Given** a `po` session registered `idle` and a state at `restore-sent` with a checkpoint id  
**When** the use case ticks at once, 301 s later and 301 s after that with no read seen  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z
  session=$(python3 "$RUN_DIR/session-id.py" po)
  latest=$(python3 -c "import json,sys; lines=[json.loads(l) for l in open(sys.argv[1])]; print([r for r in lines if r[\"scope\"]==\"checkpoint\"][-1][\"id\"])" "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl")
  python3 "$RUN_DIR/seed-state.py" "$session" restore-sent 0 "$latest"
  uv run --no-project --with jsonschema python3 "$RUN_DIR/drive-restore.py" "$RUN_DIR/evidence/tc-2509-messages.jsonl" "$session" > "$RUN_DIR/evidence/tc-2509-report.txt"
  cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-2509-health.json"
'  
**Then** exactly two restore messages were built, the same text twice — verify: `wc -l < "$RUN_DIR/evidence/tc-2509-messages.jsonl"` prints `2`, and `cmp -s <(sed -n 1p "$RUN_DIR/evidence/tc-2509-messages.jsonl") <(sed -n 2p "$RUN_DIR/evidence/tc-2509-messages.jsonl"); echo $?` prints `0`  
**And** the first tick opened no problem and the last one opened exactly one — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print([t['problems'] for t in d['ticks']])" "$RUN_DIR/evidence/tc-2509-report.txt"` shows no `compaction:po` in the first two and it in the last  
**And** the problem says the checkpoint was not read — verify: `python3 -c "import json,sys; print([p['message'] for p in json.load(open(sys.argv[1]))['problems'] if p['key']=='compaction:po'])" "$RUN_DIR/evidence/tc-2509-health.json"` prints `po read no checkpoint within 5 minutes of two restore messages`  
**And** the step returns to `normal` — verify: `python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['state']['phase'])" "$RUN_DIR/evidence/tc-2509-report.txt"` prints `normal`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json"
python3 - "$FACTORY_HOME/registry/health.json" <<'PY'
import json, sys
document = json.load(open(sys.argv[1]))
document["problems"] = [p for p in document["problems"] if p["key"] != "compaction:po"]
open(sys.argv[1], "w").write(json.dumps(document, indent=2) + "\n")
PY
```

## Observed (2026-11-01)

1. `tc-2509-messages.jsonl` held two identical restore messages, both naming the checkpoint of the seeded
   state and the fixed id `po`.
2. The report's three ticks carried `timer:publishing.loop` only, then the same, then
   `timer:publishing.loop` and `compaction:po`.
3. The problem read `po read no checkpoint within 5 minutes of two restore messages`, and the state ended
   at `phase: normal` with the checkpoint id kept.
