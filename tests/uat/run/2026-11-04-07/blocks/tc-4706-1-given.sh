export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4706-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4706-harness.txt"
. "$HARNESS/env.sh"
SEED="$RUN_DIR/tc-4706-seed"
rm -rf "$SEED"
git clone --quiet "$UAT_ORIGIN" "$SEED"
git -C "$SEED" switch --quiet -c story/4-7-app
cat > "$SEED/start.sh" <<'SH'
#!/bin/sh
echo "start attempt failed" >&2
exit 1
SH
chmod +x "$SEED/start.sh"
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "an app that does not start"
git -C "$SEED" push --quiet origin story/4-7-app
git -C "$FACTORY_HOME/work" fetch --quiet origin
SHA=$(git -C "$SEED" rev-parse HEAD)
echo "sha=$SHA" > "$RUN_DIR/evidence/tc-4706-sha.txt"
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
git -C "$FACTORY_HOME/work" worktree add --quiet --detach "$VALIDATOR" "$SHA"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4706)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4706-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" 4-7 \
  > "$RUN_DIR/evidence/tc-4706-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4706-session.txt"
