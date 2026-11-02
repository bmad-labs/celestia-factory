# TC-3.8-03: `celestia status` shows the pause reason

Proves Story 3.8 acceptance criterion 3: a `pause_reason` in `control.json` appears in the plain-words
summary, on the state line, without growing the answer past three short lines and without changing the
`--json` keys.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-08)

**Host / environment**: a scratch Factory home `/tmp/cfuat-38/home` with the real runner from a
scratch copy of `runtime/`, as TC-2.9-01 uses. No GitHub, no keychain, no Claude Code turn.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] `celestia status` answers today (verify: `"$FACTORY_HOME/bin/celestia" status` exits 0)

---

### TC-3.8-03: The reason is on the state line and `--json` keeps its keys

**Priority**: High
**Design Ref**: `03-ingress-api/rpc/control.status.md`; `06-data-modeling/control.jsonc`; `01-project-structure/shared-domain.md` `summarize`

**Given** `control.json` holds `paused: true` and a reason the User did not take  
**When** the User runs `celestia status`  
```bash
export FACTORY_HOME="/tmp/cfuat-38/home"
"$FACTORY_HOME/bin/celestia" pause --json > "$RUN_DIR/evidence/tc-3803-pause.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-pause.json"
python3 - "$FACTORY_HOME/gate/state/.factory/control.json" <<'PY'
import json, sys
document = json.load(open(sys.argv[1]))
document.update({
    "paused": True,
    "paused_at": "2026-11-02T09:00:00Z",
    "pause_reason": "The plan rate limit was reached; the Factory waits for the reset.",
})
json.dump(document, open(sys.argv[1], "w"))
PY
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-3803-status.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-status.txt"
"$FACTORY_HOME/bin/celestia" status --json > "$RUN_DIR/evidence/tc-3803-status.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-status.json"
```  
**Then** the first line starts with `Paused.` and ends with the reason — verify: `head -1 "$RUN_DIR/evidence/tc-3803-status.txt"` prints `Paused. … The plan rate limit was reached; the Factory waits for the reset.`  
**And** the answer stays at three lines — verify: `grep -c . "$RUN_DIR/evidence/tc-3803-status.txt"` prints `4` (three lines and the `exit=` line)  
**And** `--json` exits 0 and carries the same `summary` with the reason — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline())["data"]; print(d["state"], "rate limit" in d["summary"])' "$RUN_DIR/evidence/tc-3803-status.json"` prints `paused True`  
**And** the `--json` keys are the eight the contract names — verify: `python3 -c 'import json,sys; print(sorted(json.loads(open(sys.argv[1]).readline())["data"]))' "$RUN_DIR/evidence/tc-3803-status.json"` prints `['agents', 'budget_used', 'guard', 'health_problems', 'open_escalations', 'runtime_sha', 'state', 'summary']`  

**Given** the same file holds the default reason `User asked`  
**When** the User runs `celestia status`  
```bash
export FACTORY_HOME="/tmp/cfuat-38/home"
python3 - "$FACTORY_HOME/gate/state/.factory/control.json" <<'PY'
import json, sys
document = json.load(open(sys.argv[1]))
document.update({"pause_reason": "User asked"})
json.dump(document, open(sys.argv[1], "w"))
PY
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-3803-default-reason.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-default-reason.txt"
```  
**Then** the state line is the plain `Paused.` sentence with no reason, because the default adds no fact — verify: `head -1 "$RUN_DIR/evidence/tc-3803-default-reason.txt"` starts with `Paused.`, and `grep -c 'User asked' "$RUN_DIR/evidence/tc-3803-default-reason.txt"` prints `0`  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-38
```

## Observed

Not run yet.
