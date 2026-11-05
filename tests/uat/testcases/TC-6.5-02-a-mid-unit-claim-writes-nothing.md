# TC-6.5-02: A Story that is not its unit's last writes no PO notice

Proves Story 6.5 acceptance criterion 1's boundary (`epics.md:1765-1768`, AD-20): the look-ahead rings the
PO only when the claimed Story ends its work unit, so a claim with another Story of the same unit still
ahead writes nothing and rings nobody.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the
real `runner_app.py`. The gate's `merge/` worktree holds a three-Story approved unit; the claim is the
first Story, and two more of that unit follow it in the build order. No real GitHub, keychain, product
repo, Claude Code turn or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.5-02: a mid-unit claim stays silent

**Priority**: Critical
**Design Ref**: `shared/domain/rules/plan_lookahead.py` `last_story_of_unit`;
`modules/story/usecases/set_run_state_usecase.py` `_look_ahead`; AD-20; `epics.md:1765-1768`

**Given** a fresh harness home, an approved three-Story unit, and an idle PO session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6502-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6502-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
python3 - "$SPECS/factory-plan.yaml" <<'PY'
import sys
ref = """      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-{n}
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
"""
stories = "".join(
    f"""  - id: 6-{n}
    unit: epic-6
    title: Story 6-{n}
    kind: feature
    depends_on: []
    touches: ["src/part{n}/**"]
    blueprint_refs:
{ref.format(n=n)}"""
    for n in (1, 2, 3)
)
text = f"""version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature spans three Stories.
    approved_by: 0199a6f0-0652-7000-8000-000000000652
stories:
{stories}"""
open(sys.argv[1], "w", encoding="utf-8").write(text)
PY
printf -- '---\ntitle: Story 6-1\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-1-one.md"
printf -- '---\ntitle: Story 6-2\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-2-two.md"
printf -- '---\ntitle: Story 6-3\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-3-three.md"
# Evidence only: block 3 rebuilds the home, so the first plan is copied out before it goes.
cp "$SPECS/factory-plan.yaml" "$RUN_DIR/evidence/tc-6502-plan.yaml"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" po po "Nahida" \
  > "$RUN_DIR/evidence/tc-6502-po-session.txt" 2>&1
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6502-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6502-po-session.txt"
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6502-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6502-harness.txt"` prints `1`)  
**And** the plan holds three Stories of the one unit (verify: `grep -c '^  - id: 6-' "$SPECS/factory-plan.yaml"` prints `3`)  
**And** the PO and the DM shells are registered sessions (verify: `grep -c 'registered po po Nahida' "$RUN_DIR/evidence/tc-6502-po-session.txt"` prints `1` and `grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6502-dm-session.txt"` prints `1`)  

**When** the Delivery Manager claims the first Story of that unit  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:6-1:1", "story_id": "6-1", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6502-claim.json" 2>&1
cat "$RUN_DIR/evidence/tc-6502-claim.json"
cp "$FACTORY/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-6502-po-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-6502-po-bell.txt" 2>/dev/null || true
tail -n 1 "$FACTORY/runs/6-1/state.jsonl" > "$RUN_DIR/evidence/tc-6502-claim-record.json"
python3 - "$RUN_DIR/evidence/tc-6502-po-inbox.jsonl" "$RUN_DIR/evidence/tc-6502-claim-record.json" \
  "$RUN_DIR/evidence/tc-6502-po-bell.txt" > "$RUN_DIR/evidence/tc-6502-facts.txt" <<'PY'
import json, sys
try:
    rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
except OSError:
    rows = []
record = json.load(open(sys.argv[2], encoding="utf-8"))
try:
    bell = open(sys.argv[3], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len([row for row in rows if row["kind"] == "inbox.item"]))
print("move", record["from"], record["to"], record["lab_id"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6502-facts.txt"
```  
**Then** the claim answered `ok` and moved the run to `claimed` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6502-claim.json"` prints `1` and `grep -c '^move None claimed lab-1$' "$RUN_DIR/evidence/tc-6502-facts.txt"` prints `1`)  
**And** the PO's inbox holds no item (verify: `grep -c '^items 0$' "$RUN_DIR/evidence/tc-6502-facts.txt"` prints `1`)  
**And** the runner rang no doorbell for the PO (verify: `grep -c '^wakes 0$' "$RUN_DIR/evidence/tc-6502-facts.txt"` prints `1`)  

**When** the Delivery Manager claims the unit's last Story in a second home  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
"$HARNESS/stop-harness.sh" > "$RUN_DIR/evidence/tc-6502-stop.txt" 2>&1
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6502-harness-again.txt" 2>&1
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
    reason: One Feature spans two Stories.
    approved_by: 0199a6f0-0652-7000-8000-000000000652
stories:
  - id: 6-1
    unit: epic-6
    title: Story 6-1
    kind: feature
    depends_on: []
    touches: ["src/part1/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 6-2
    unit: epic-6
    title: Story 6-2
    kind: feature
    depends_on: ["6-1"]
    touches: ["src/part2/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Story 6-1\nstatus: done\n---\n' > "$SPECS/spec-6-1-one.md"
printf -- '---\ntitle: Story 6-2\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-2-two.md"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" po po "Nahida" \
  > "$RUN_DIR/evidence/tc-6502-po-session-again.txt" 2>&1
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6502-dm-session-again.txt" 2>&1
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:6-2:1", "story_id": "6-2", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6502-claim-last.json" 2>&1
cat "$RUN_DIR/evidence/tc-6502-claim-last.json"
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print("items", len([r for r in rows if r["kind"] == "inbox.item"]))' \
  "$FACTORY/agents/po/inbox.jsonl" > "$RUN_DIR/evidence/tc-6502-facts-last.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6502-facts-last.txt"
```  
**Then** the second home answered and the claim moved the last Story to `claimed` (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6502-harness-again.txt"` prints `1` and `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6502-claim-last.json"` prints `1`)  
**And** that same plan position now writes one notice, so the silence above came from the Story's place, not from a dead path (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6502-facts-last.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
