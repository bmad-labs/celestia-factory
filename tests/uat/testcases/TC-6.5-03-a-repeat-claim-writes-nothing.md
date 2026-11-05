# TC-6.5-03: A repeat claim of the last Story writes no second notice

Proves Story 6.5 acceptance criterion 1's one-item rule (`epics.md:1765-1768`, AD-20, D10): the look-ahead
is keyed by the unit, so the same unit's last Story claimed twice — once, then again after a park — finds
the item it already wrote, writes no second `notice` and rings no second wake.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the
real `runner_app.py`. The gate's `merge/` worktree holds a two-Story approved unit and the PO and the DM
are registered sessions. The claim, the park and the second claim are real `celestia run set` calls. No
real GitHub, keychain, product repo, Claude Code turn or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.5-03: one unit, one notice, two claims

**Priority**: High
**Design Ref**: `modules/story/usecases/set_run_state_usecase.py` `_look_ahead`;
`shared/domain/rules/inbox.py` `notice`; `01-project-structure/modules.md`; D10; AD-20;
`epics.md:1765-1768`

**Given** a fresh harness home, an approved two-Story unit, and one registered PO session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6503-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6503-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature spans both Stories.
    approved_by: 0199a6f0-0653-7000-8000-000000000653
stories:
  - id: 6-1
    unit: epic-6
    title: Release report when a Feature is done
    kind: feature
    depends_on: []
    touches: ["src/release/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 6-2
    unit: epic-6
    title: Problems the User files become Stories
    kind: feature
    depends_on: ["6-1"]
    touches: ["src/observe/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Release report when a Feature is done\nstatus: done\n---\n' > "$SPECS/spec-6-1-release.md"
printf -- '---\ntitle: Problems the User files become Stories\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-2-issues.md"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" po po "Nahida" \
  > "$RUN_DIR/evidence/tc-6503-po-session.txt" 2>&1
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6503-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6503-po-session.txt"
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6503-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6503-harness.txt"` prints `1`)  
**And** the PO and the DM shells are registered sessions (verify: `grep -c 'registered po po Nahida' "$RUN_DIR/evidence/tc-6503-po-session.txt"` prints `1` and `grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6503-dm-session.txt"` prints `1`)  

**When** the Delivery Manager claims the unit's last Story, parks it, and claims it again  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:6-2:1", "story_id": "6-2", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 8
  celestia run set <<"JSON"
{"request_id": "delivery-manager:park:6-2:1", "story_id": "6-2", "to": "parked", "reason": "The User reviews the plan first"}
JSON
  sleep 8
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:6-2:2", "story_id": "6-2", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6503-moves.json" 2>&1
cat "$RUN_DIR/evidence/tc-6503-moves.json"
cp "$FACTORY/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-6503-po-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-6503-po-bell.txt" 2>/dev/null || true
cat "$FACTORY/runs/6-2/state.jsonl" > "$RUN_DIR/evidence/tc-6503-run.json"
python3 - "$RUN_DIR/evidence/tc-6503-po-inbox.jsonl" "$RUN_DIR/evidence/tc-6503-run.json" \
  "$RUN_DIR/evidence/tc-6503-po-bell.txt" > "$RUN_DIR/evidence/tc-6503-facts.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
items = [row for row in rows if row["kind"] == "inbox.item"]
moves = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
try:
    bell = open(sys.argv[3], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len(items))
print("ids", ",".join(item["request_id"] for item in items))
print("moves", ",".join(move["to"] for move in moves))
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6503-facts.txt"
```  
**Then** both claims and the park answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6503-moves.json"` prints `3`)  
**And** the run log holds the two claims and the park in order (verify: `grep -c '^moves claimed,parked,claimed$' "$RUN_DIR/evidence/tc-6503-facts.txt"` prints `1`)  
**And** the PO's inbox holds exactly one item for the unit (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6503-facts.txt"` prints `1` and `grep -c '^ids runner:next-unit:epic-6:[0-9a-f]\{12\}$' "$RUN_DIR/evidence/tc-6503-facts.txt"` prints `1`)  
**And** the runner rang the PO's doorbell once, not twice (verify: `grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6503-facts.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
