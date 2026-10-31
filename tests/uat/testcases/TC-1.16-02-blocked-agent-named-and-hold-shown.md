# TC-1.16-02: A blocked Agent is named and a held Agent reads held

Proves Story 1.16 acceptance criterion 2 and the held part of criterion 1 on the real runner and the real
CLI: an Agent blocked on a permission prompt is named, and the summary says to look in its tab; an Agent
the User holds shows `held` even while its own status is `idle`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-05`).

**Host / environment**: the same scratch Factory as TC-1.16-01, with the same five registered Agents and
the 92 % budget. `celestia hold Zhongli` sets the hold through the real CLI, so the fixed id comes from the
session's display name.

## Preconditions

- [ ] `$PROJECT_ROOT` and `$RUN_DIR/evidence/` exist (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] TC-1.16-01 ran, so `review-lead` is `blocked` and no Agent is held
  (verify: `python3 -c 'import json,os; print(json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/control.json"))["holds"])'`
  prints `[]`)

---

### TC-1.16-02: A held Agent and a blocked Agent are both visible

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-12 "Status source" (`waiting` marks the Agent `blocked`) and the `hold` flag; `06-data-modeling/control.jsonc`

**Given** the Review Lead's session is `waiting` on a permission prompt and the Architect is `idle`  
**When** the User runs `celestia hold Zhongli` and then `celestia status`  
```bash
"$FACTORY_HOME/bin/celestia" hold Zhongli > "$RUN_DIR/evidence/tc-1602-hold.txt" 2>&1
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-1602-status.txt" 2>&1
"$FACTORY_HOME/bin/celestia" status --json > "$RUN_DIR/evidence/tc-1602-status.json" 2>&1
```  
**Then** the hold is recorded under the fixed id  
  — verify: `python3 -c 'import json,os; print(json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/control.json"))["holds"])'` prints `['architect']`  
**And** the first line counts one held Agent and no longer counts the Architect as idle  
  — verify: `head -1 "$RUN_DIR/evidence/tc-1602-status.txt"` prints `Running. 3 working, 1 blocked, 1 held.`  
**And** the third line names the blocked Agent and says to look in its tab  
  — verify: `sed -n '3p' "$RUN_DIR/evidence/tc-1602-status.txt"` prints `Neuvillette is blocked. Look in its tab. No question for you.`  
**And** `--json` keeps one entry per Agent with its own status and the hold flag  
  — verify: `python3 -c 'import json,sys; print([(a["display_name"], a["status"], a["hold"]) for a in json.load(open(sys.argv[1]))["data"]["agents"]])' "$RUN_DIR/evidence/tc-1602-status.json"` prints `[('Nahida', 'busy', False), ('Zhongli', 'idle', True), ('Domain Keeper', 'busy', False), ('Neuvillette', 'blocked', False), ('Asmoday', 'busy', False)]`  

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" hold Zhongli --off
rm -rf "$FACTORY_HOME"
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-05/summary.md`.
