# TC-1.13-02: One battery warning per battery period

Proves Story 1.13 acceptance criterion 2 on a real runner: while the Mac draws from its battery, the
loop records one `battery` health problem, which `celestia status` prints as a warning to the User;
further loops keep that one problem, and AC power closes it, so the next period warns again.

**Status**: BLOCKED (2026-11-03). The macOS 15 VM has no battery: `pmset -g batt` reads
`Now drawing from 'AC Power'` and `hw.model` is `VirtualMac2,1`. Nothing in the Factory fakes the power
source on a real runner, so no battery period can start. Run this case on a Mac that runs on battery, or
on one whose cable can be removed during the run.

**Host / environment**: a Mac, running the real runner against a scratch Factory home. No GitHub access,
no keychain, no product repo, no Agent session.

## Preconditions

- [ ] `$PROJECT_ROOT` names the Factory checkout, and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves the scratch home (verify: `pgrep -fl "runner_app.py --home $FACTORY_HOME"` prints one pid)
- [ ] The Mac draws from its battery — verify: `pmset -g batt | head -1` prints `Now drawing from 'Battery Power'`
- [ ] No `battery` problem is open yet (verify: `! grep -q '"battery"' "$FACTORY_HOME/registry/health.json" 2>/dev/null` exits 0)

---

### TC-1.13-02: Warn once on battery, warn again after a new period

**Priority**: High
**Design Ref**: `04-egress-api/macos-host.md` "Power and processes" (Battery row, R17); `ARCHITECTURE-SPINE.md` AD-1 "On battery, it warns the User once"; `modules/control/usecases/watch_power_usecase.py`; `modules/control/models/presenters/factory_status_presenter.py`

**Given** the Mac draws from its battery — verify: `pmset -g batt | head -1 > "$RUN_DIR/evidence/tc-1302-source.txt"; cat "$RUN_DIR/evidence/tc-1302-source.txt"` prints `Now drawing from 'Battery Power'`  

**When** the loop has run once  
```bash
sleep 65
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-1302-health-once.json"
```

**Then** exactly one `battery` problem is open — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["RUN_DIR"]+"/evidence/tc-1302-health-once.json")); rows=[p for p in d["problems"] if p["key"]=="battery"]; print(len(rows), rows[0]["message"])'` prints `1 The Mac runs on battery power. Plug it in: macOS can sleep the Factory while it works.`  
**And** `celestia status` names it to the User — verify: `"$FACTORY_HOME/bin/celestia" status` prints a summary ending `Health problems: The Mac runs on battery power. Plug it in: macOS can sleep the Factory while it works.`  

**When** two more loops have run  
```bash
sleep 65
sleep 65
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-1302-health-thrice.json"
```

**Then** the problem is still one, with its original `since` — verify: `python3 -c 'import json,os; a=json.load(open(os.environ["RUN_DIR"]+"/evidence/tc-1302-health-once.json")); b=json.load(open(os.environ["RUN_DIR"]+"/evidence/tc-1302-health-thrice.json")); rows=lambda d: [p for p in d["problems"] if p["key"]=="battery"]; print(len(rows(b)), rows(a)[0]["since"] == rows(b)[0]["since"])'` prints `1 True`  

**When** the User plugs the Mac in and one loop has run  
```bash
sleep 65
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-1302-health-ac.json" 2>/dev/null || echo "{}" > "$RUN_DIR/evidence/tc-1302-health-ac.json"
```

**Then** the warning is closed — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["RUN_DIR"]+"/evidence/tc-1302-health-ac.json")); print([p["key"] for p in d.get("problems", []) if p["key"]=="battery"])'` prints `[]`  

**When** the User unplugs the Mac again and one loop has run  
```bash
sleep 65
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-1302-health-again.json"
```

**Then** the new period warns again — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["RUN_DIR"]+"/evidence/tc-1302-health-again.json")); print(len([p for p in d["problems"] if p["key"]=="battery"]))'` prints `1`  

**Cleanup**:
```bash
rm -rf "$FACTORY_HOME"
rm -f "$RUN_DIR"/evidence/tc-1302-*
```
