# TC-6.5-01: The last Story of a work unit writes one PO notice and one wake

Proves Story 6.5 acceptance criterion 1 (`epics.md:1765-1768`, AD-20, AD-12): when the last Story of the
current work unit moves to `claimed`, the runner writes one `notice` `inbox.item` to the PO Agent and
rings its doorbell, so the PO opens the next unit's Plan PR while the current unit still builds.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the
real `runner_app.py`. The gate's `merge/` worktree holds a two-Story plan whose one unit is approved and
whose first Story is `done`; one registered `po` session is idle, so a wake can ring. No real GitHub,
keychain, product repo, Claude Code turn or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.5-01: one notice, one wake, and the unit that ends

**Priority**: Critical
**Design Ref**: `shared/domain/rules/plan_lookahead.py` `last_story_of_unit`;
`modules/story/usecases/set_run_state_usecase.py` `_look_ahead`; `shared/domain/rules/inbox.py`
`notice`; `02-factory-records/inbox.item.md`; D10; AD-12, AD-20; `epics.md:1765-1768`

**Given** a fresh harness home, an approved two-Story unit, and an idle PO session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6501-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6501-harness.txt"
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
    approved_by: 0199a6f0-0650-7000-8000-000000000650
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
  > "$RUN_DIR/evidence/tc-6501-po-session.txt" 2>&1
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6501-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6501-po-session.txt"
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6501-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6501-harness.txt"` prints `1`)  
**And** the PO and the DM shells are registered sessions (verify: `grep -c 'registered po po Nahida' "$RUN_DIR/evidence/tc-6501-po-session.txt"` prints `1` and `grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6501-dm-session.txt"` prints `1`)  
**And** the PO inbox holds no item before the claim (verify: `test ! -s "$FACTORY/agents/po/inbox.jsonl"; echo $?` prints `0`)  

**When** the Delivery Manager claims the unit's last Story  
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
  sleep 12
' > "$RUN_DIR/evidence/tc-6501-claim.json" 2>&1
cat "$RUN_DIR/evidence/tc-6501-claim.json"
cp "$FACTORY/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-6501-po-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-6501-po-bell.txt" 2>/dev/null || true
tail -n 1 "$FACTORY/runs/6-2/state.jsonl" > "$RUN_DIR/evidence/tc-6501-claim-record.json"
python3 - "$RUN_DIR/evidence/tc-6501-po-inbox.jsonl" "$RUN_DIR/evidence/tc-6501-claim-record.json" \
  "$RUN_DIR/evidence/tc-6501-po-bell.txt" > "$RUN_DIR/evidence/tc-6501-facts.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
items = [row for row in rows if row["kind"] == "inbox.item"]
record = json.load(open(sys.argv[2], encoding="utf-8"))
try:
    bell = open(sys.argv[3], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len(items))
for item in items:
    print("item", item["to"], item["item"])
    print("id", item["request_id"])
    print("move", record["from"], record["to"], record["lab_id"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6501-facts.txt"
```  
**Then** the claim answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6501-claim.json"` prints `1`)  
**And** the claim moved the run to `claimed` in `lab-1` (verify: `grep -c '^move None claimed lab-1$' "$RUN_DIR/evidence/tc-6501-facts.txt"` prints `1`)  
**And** the PO's inbox holds exactly one item, a `notice` addressed to `po` (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6501-facts.txt"` prints `1` and `grep -c '^item po notice$' "$RUN_DIR/evidence/tc-6501-facts.txt"` prints `1`)  
**And** the item is keyed by the unit that is ending (verify: `grep -c '^id runner:next-unit:epic-6:[0-9a-f]\{12\}$' "$RUN_DIR/evidence/tc-6501-facts.txt"` prints `1`)  
**And** the runner rang the PO's doorbell once (verify: `grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6501-facts.txt"` prints `1`)  

**When** the PO reads the item's summary  
```bash
export RUN_DIR
python3 - "$RUN_DIR/evidence/tc-6501-po-inbox.jsonl" > "$RUN_DIR/evidence/tc-6501-summary.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
item = [row for row in rows if row["kind"] == "inbox.item"][0]
print("summary", item["summary"])
print("ref", item["ref"])
PY
cat "$RUN_DIR/evidence/tc-6501-summary.txt"
```  
**Then** the summary names the unit and says the next plan is due (verify: `grep -c '^summary The last Story of epic-6 is claimed; the next unit.s plan is due' "$RUN_DIR/evidence/tc-6501-summary.txt"` prints `1`)  
**And** the ref is that unit's path in the Blueprint (verify: `grep -c '^ref .ai-aftifacts/planning-artifacts/epics.md$' "$RUN_DIR/evidence/tc-6501-summary.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
