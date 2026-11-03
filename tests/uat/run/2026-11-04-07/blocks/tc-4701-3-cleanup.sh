tmux -L celestia kill-window -t uat-4701 2>/dev/null || true
rm -f "$RUN_DIR/tc-4701.sh" "$RUN_DIR/tc-4701.json"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
