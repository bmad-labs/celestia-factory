export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4707-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
tmux -L celestia kill-window -t uat-4707 2>/dev/null || true
git -C "$VALIDATOR" worktree remove --force .app 2>/dev/null || true
rm -rf "$VALIDATOR/.runs" "$VALIDATOR/app-start-$SHA12.log"
git -C "$VALIDATOR" worktree prune
rm -rf "$RUN_DIR/tc-4707-seed" "$RUN_DIR/tc-4707.sh" "$RUN_DIR/tc-4707-fail.json"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
