# TC-8.1-02: The Delivery Manager's list survives a restart

Proves Story 8.1 acceptance criterion 3 (`epics.md:2058-2060`, FR-41) on a real court: a `contacts.json` the
Delivery Manager wrote with `celestia contacts set` keeps that list when the Factory starts again. The runner
seeds only the Roles that have no list, and it writes no change when nothing is missing.

**Status**: NOT RUN — runnable on the VM after TC-8.1-01, in the same court

**Host / environment**: the VM `factory-lab`, headless. The court TC-8.1-01 left running: five sessions, the
seeded file, the real `celestia` CLI, the Factory's private tmux server. The Delivery Manager's own pane sends
the command, so the caller is a bound session. This case runs one `stop` and one more `start`, so it spends the
day's Claude budget again.

**Harness gate**: Control YES — the agent types into the Delivery Manager's own pane and runs the real
`celestia stop` and `celestia start`. Observation YES — it reads the file before the stop, after the stop and
after the restart, and compares the three.

## Preconditions

- [ ] TC-8.1-01 PASSED in this run folder, and its court still runs (verify:
  `"$FACTORY_HOME/bin/celestia" status` starts `Running.`)  
- [ ] `$STATE/.factory/contacts.json` holds the five seeded lists (verify:
  `python3 -c 'import json,sys;print(sorted(json.load(open(sys.argv[1]))["may_message"]))' "$STATE/.factory/contacts.json"`
  prints the five fixed ids)  
- [ ] The Delivery Manager's pane is registered (verify:
  `python3 -c 'import json,sys;print([s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"]=="delivery-manager"])' "$FACTORY_HOME/registry/sessions.json"`
  prints one pane id)  

---

### TC-8.1-02: The Delivery Manager's list is kept, the four missing ones are added once

**Priority**: Critical
**Design Ref**: `epics.md:2058-2060` (Story 8.1 AC 3); `ARCHITECTURE-SPINE.md` AD-3 ("adds only the Roles that
are missing and rewrites no list that exists"), AD-11; `modules/talk/usecases/seed_contacts_usecase.py`

**Given** the seeded court from TC-8.1-01  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export BLUEPRINT="$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"

DM_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "delivery-manager"))' \
  "$FACTORY_HOME/registry/sessions.json")"
# A line typed during the boot turn is queued; wait until the Delivery Manager is `idle`, so the command runs
# in this turn.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- python3 -c \
  'import json,sys; sys.exit(0 if any(s["agent_id"] == "delivery-manager" and s["status"] == "idle" for s in json.load(open(sys.argv[1]))["sessions"]) else 1)' \
  "$FACTORY_HOME/registry/sessions.json"
```  
**When** the Delivery Manager replaces the file with one list of its own, from its own pane  
```bash
cat > "$RUN_DIR/evidence/tc-8102-set.sh" <<'SH'
#!/bin/sh
OUT="$1/tc-8102-set.json"
"$FACTORY_HOME/bin/celestia" contacts set --request-id uat:8.1:1 \
  --contacts '{"delivery-manager": ["review-lead"]}' | tee "$OUT"
SH
chmod +x "$RUN_DIR/evidence/tc-8102-set.sh"
# `-l` sends the line literally. Without it tmux reads the string as key names and the pane receives
# nothing, which reads downstream as "the Delivery Manager never answered".
tmux -L celestia send-keys -l -t "$DM_PANE" "!sh $RUN_DIR/evidence/tc-8102-set.sh $RUN_DIR/evidence"
tmux -L celestia send-keys -t "$DM_PANE" Enter

# Wait on the file the DM's own call writes, not on a guessed delay.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 120 5 -- python3 -c \
  'import json,sys; d=json.load(open(sys.argv[1])); m=d["may_message"]; sys.exit(0 if m.get("delivery-manager") == ["review-lead"] and d["updated_by"] == "delivery-manager" else 1)' \
  "$STATE/.factory/contacts.json"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8102-before.json"
```  
**Then** the Delivery Manager's call answered ok and the file holds only its list  
(verify: `python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["code"])' "$RUN_DIR/evidence/tc-8102-set.json"` prints `CF000`,
and `tc-8102-checks.txt` prints `dm-list-before True`)  

**When** the Factory stops and starts again  
```bash
export RUN_DIR PROJECT_ROOT PRODUCT_ROOT FACTORY_HOME BLUEPRINT STATE CELESTIA
cd "$PRODUCT_ROOT"
"$CELESTIA" stop 2>&1 | tee "$RUN_DIR/evidence/tc-8102-stop.txt"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8102-after-stop.json"
"$CELESTIA" start "$BLUEPRINT" 2>&1 | tee "$RUN_DIR/evidence/tc-8102-start.txt"
# Five registered sessions is the state that proves the second start brought the court up.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- python3 -c \
  'import json,sys; sys.exit(0 if len(json.load(open(sys.argv[1]))["sessions"]) == 5 else 1)' \
  "$FACTORY_HOME/registry/sessions.json"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8102-after-restart.json"

python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8102-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
before = json.loads((evidence / "tc-8102-before.json").read_text(encoding="utf-8"))
after_stop = json.loads((evidence / "tc-8102-after-stop.json").read_text(encoding="utf-8"))
after_restart = json.loads((evidence / "tc-8102-after-restart.json").read_text(encoding="utf-8"))
roles = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
dm = ["review-lead"]
checks = {
    "dm-list-before": before["may_message"] == {"delivery-manager": dm}
    and before["updated_by"] == "delivery-manager",
    "dm-list-kept": after_stop["may_message"]["delivery-manager"] == dm
    and after_restart["may_message"]["delivery-manager"] == dm,
    "four-added-once": sorted(after_restart["may_message"]) == sorted(roles)
    and all(len(after_restart["may_message"][role]) == 4 for role in roles if role != "delivery-manager"),
    "runner-topped-up": after_restart["updated_by"] == "runner",
    "stop-wrote-nothing": after_stop["may_message"] == before["may_message"],
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
cat "$RUN_DIR/evidence/tc-8102-checks.txt"
```  
**Then** the Delivery Manager's list is equal in the file before the stop, after the stop and after the restart  
(verify: `tc-8102-checks.txt` prints `dm-list-before True`, `dm-list-kept True` and `stop-wrote-nothing True`)  
**And** the restart added the four Roles that had no list, once each, and marked the file `runner`  
(verify: `tc-8102-checks.txt` prints `four-added-once True` and `runner-topped-up True`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8102-checks.txt"` prints `1`)  

**Cleanup**:
```bash
"$CELESTIA" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
```
