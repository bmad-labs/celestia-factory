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
