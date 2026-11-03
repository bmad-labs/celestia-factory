tmux -L celestia kill-window -t uat-4703 2>/dev/null || true
tmux -L celestia kill-window -t uat-4703-dev 2>/dev/null || true
rm -f "$RUN_DIR"/tc-4703*.sh "$RUN_DIR"/tc-4703*.json
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
