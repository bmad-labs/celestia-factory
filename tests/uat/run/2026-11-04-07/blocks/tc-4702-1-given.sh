export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4702-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4702-harness.txt"
. "$HARNESS/env.sh"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4702)
DEV_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4702-dev)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
DEV_PANE_PID=$(tmux -L celestia list-panes -t "$DEV_PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID dev_pane=$DEV_PANE_ID dev_pid=$DEV_PANE_PID" \
  > "$RUN_DIR/evidence/tc-4702-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" \
  > "$RUN_DIR/evidence/tc-4702-session.txt" 2>&1
SESSION_PID="$DEV_PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Keqing" \
  >> "$RUN_DIR/evidence/tc-4702-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4702-session.txt"
