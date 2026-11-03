export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
tmux -L celestia kill-window -t uat-4706 2>/dev/null || true
git -C "$VALIDATOR" worktree remove --force .app 2>/dev/null || true
rm -rf "$VALIDATOR/.runs"
git -C "$VALIDATOR" worktree prune
rm -rf "$RUN_DIR/tc-4706-seed" "$RUN_DIR/tc-4706.sh" "$RUN_DIR/tc-4706-help.json"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
