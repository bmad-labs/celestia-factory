# TC-4.7-03: The Validator moves the run to `validating` at the SHA the result names

Proves Story 4.7 acceptance criterion 1 (`epics.md:1359-1360`, AD-11): from a `building` run the Dev Agent's
`celestia run set` `to: validating` is `CF303`, then a Validator's same call with a `sha` and its `lab_id`
writes one `run.state-changed` `building → validating` carrying both. The Dev call comes first, while the
run is still `building`; from `validating` the table has no move and answers `CF302`.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-08/`), 7/7 checks.

The Given now seeds the plan the runner reads, in the gate's `merge/` worktree, because `run set` refuses
`CF411` for a Story the plan lacks. The When sets `$STATE` itself, because each block runs in its own
shell, so a variable the Given set is not there.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home served by the real `runner_app.py`, a `building` run seeded in the state worktree, and two
panes registered as `lab-1-validator` and `lab-1-dev`. No window is observed, so the case needs no `cua-vm`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-03: one `building → validating` move with the SHA

**Priority**: Critical
**Design Ref**: `designs/README.md:165`; AD-11 `:341`; `shared/domain/entities/run.py` `RUN_STATE_MOVES`;
`modules/story/usecases/set_run_state_usecase.py` `_fields`; `epics.md` Story 4.7

**Given** a fresh harness home, a `building` run for Story `4-7`, and two registered panes  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4703-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4703-harness.txt"
. "$HARNESS/env.sh"
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
mkdir -p "$(dirname "$PLAN")"
cat > "$PLAN" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The Lab, the Validator and the app under test share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-7
    unit: epic-4
    title: Validate the app under test in a Lab
    kind: feature
    depends_on: []
    touches: ["src/app/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-7
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"
mkdir -p "$(dirname "$STATE")"
python3 - "$STATE" <<'PY'
import json, sys
rows = [
    {"id": "0199a6f0-0470-7000-8000-000000000470", "time": "2026-11-04T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "uat:4703:claimed",
     "story_id": "4-7", "from": None, "to": "claimed", "lab_id": "lab-1",
     "sha": "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b", "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0471-7000-8000-000000000471", "time": "2026-11-04T08:05:00.000Z",
     "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "uat:4703:building",
     "story_id": "4-7", "from": "claimed", "to": "building", "lab_loop": 0, "review_cycle": 0},
]
open(sys.argv[1], "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
PY
grep -qx 'runs/4-7/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/4-7/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4703)
DEV_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4703-dev)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
DEV_PANE_PID=$(tmux -L celestia list-panes -t "$DEV_PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID dev_pane=$DEV_PANE_ID dev_pid=$DEV_PANE_PID" \
  > "$RUN_DIR/evidence/tc-4703-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" 4-7 \
  > "$RUN_DIR/evidence/tc-4703-session.txt" 2>&1
SESSION_PID="$DEV_PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Keqing" 4-7 \
  >> "$RUN_DIR/evidence/tc-4703-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4703-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4703-harness.txt"` prints `3`)  
**And** the plan the runner reads holds Story `4-7` (verify: `grep -c '^  - id: 4-7$' "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"` prints `1`)  
**And** the seeded log ends on `building` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(rows[-1]["to"])' "$STATE"` prints `building`)  
**And** both panes are registered (verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print(sorted(s["agent_id"] for s in rows))' "$FACTORY_HOME/registry/sessions.json"` prints `['lab-1-dev', 'lab-1-validator']`)  

**When** the Dev pane tries the move from `building`, and then the Validator pane moves the run with its `lab_id`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4703-pane.txt")
DEV_PANE_ID=$(sed -n 's/^dev_pane=\([^ ]*\) dev_pid=.*/\1/p' "$RUN_DIR/evidence/tc-4703-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
cat > "$RUN_DIR/tc-4703-validating.json" <<'JSON'
{"request_id": "lab-1-validator:run:4-7:validating:3f9a1c2b7d4e", "story_id": "4-7",
 "to": "validating", "lab_id": "lab-1", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
cat > "$RUN_DIR/tc-4703-dev.json" <<'JSON'
{"request_id": "lab-1-dev:run:4-7:validating:3f9a1c2b7d4e", "story_id": "4-7",
 "to": "validating", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
cat > "$RUN_DIR/tc-4703.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" run set < "$RUN_DIR/tc-4703-validating.json" > "$RUN_DIR/evidence/tc-4703-validating.json" 2>&1
echo "validating_exit=\$?" > "$RUN_DIR/evidence/tc-4703-validating.exit"
SH
cat > "$RUN_DIR/tc-4703-dev.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" run set < "$RUN_DIR/tc-4703-dev.json" > "$RUN_DIR/evidence/tc-4703-dev.json" 2>&1
echo "dev_exit=\$?" > "$RUN_DIR/evidence/tc-4703-dev.exit"
SH
tmux -L celestia send-keys -t "$DEV_PANE_ID" "sh $RUN_DIR/tc-4703-dev.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4703-dev.exit" && break
  sleep 1
done
cp "$STATE" "$RUN_DIR/evidence/tc-4703-dev-state.jsonl"
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4703.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4703-validating.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4703-dev.exit" "$RUN_DIR/evidence/tc-4703-dev.json" \
    "$RUN_DIR/evidence/tc-4703-validating.exit" "$RUN_DIR/evidence/tc-4703-validating.json"
cp "$STATE" "$RUN_DIR/evidence/tc-4703-state.jsonl"
```
**Then** the Dev Agent's move is `CF303` and wrote nothing — verify: `cat "$RUN_DIR/evidence/tc-4703-dev.exit"` prints `dev_exit=3` and `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"])' "$RUN_DIR/evidence/tc-4703-dev.json"` prints `CF303` and `python3 -c 'import json,sys; print(len([1 for l in open(sys.argv[1]) if l.strip()]))' "$RUN_DIR/evidence/tc-4703-dev-state.jsonl"` prints `2`  
**And** the Validator's move answered `ok` — verify: `cat "$RUN_DIR/evidence/tc-4703-validating.exit"` prints `validating_exit=0`  
**And** it wrote one `building → validating` record carrying the SHA and `lab-1` — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=rows[-1]; print(len(rows), r["agent"], r["from"], r["to"], r["lab_id"], r["sha"])' "$RUN_DIR/evidence/tc-4703-state.jsonl"` prints `3 lab-1-validator building validating lab-1 3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4703 2>/dev/null || true
tmux -L celestia kill-window -t uat-4703-dev 2>/dev/null || true
rm -f "$RUN_DIR"/tc-4703*.sh "$RUN_DIR"/tc-4703*.json
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
