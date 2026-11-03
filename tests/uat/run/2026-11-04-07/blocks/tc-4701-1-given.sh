export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4701-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4701-harness.txt"
. "$HARNESS/env.sh"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4701)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4701-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" \
  > "$RUN_DIR/evidence/tc-4701-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4701-session.txt"
FACTORY="$FACTORY_HOME/gate/state/.factory"
mkdir -p "$FACTORY/runs/4-7"
python3 - "$FACTORY/runs/4-7/state.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0480-7000-8000-000000000480", "time": "2026-11-04T08:00:00.000Z",
       "agent": "lab-1-validator", "kind": "run.state-changed",
       "request_id": "lab-1-validator:run:4-7:validating:1", "story_id": "4-7",
       "from": "building", "to": "validating", "lab_id": "lab-1", "lab_loop": 0,
       "review_cycle": 0, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(row) + "\n")
PY
printf 'runs/4-7/state.jsonl\n' >> "$FACTORY_HOME/registry/write-journal.txt"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["to"], r["lab_id"])' \
  "$FACTORY/runs/4-7/state.jsonl"
