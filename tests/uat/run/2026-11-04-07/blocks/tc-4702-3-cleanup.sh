tmux -L celestia kill-window -t uat-4702 2>/dev/null || true
tmux -L celestia kill-window -t uat-4702-dev 2>/dev/null || true
rm -f "$RUN_DIR"/tc-4702*.sh "$RUN_DIR"/tc-4702*.json
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
