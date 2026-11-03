export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4704-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
kill "$(cat "$VALIDATOR/.runs/$SHA12/app.pid")" 2>/dev/null || true
git -C "$VALIDATOR" worktree remove --force .app 2>/dev/null || true
rm -rf "$VALIDATOR/.runs/$SHA12"
git -C "$VALIDATOR" worktree prune
rm -rf "$RUN_DIR/tc-4704-seed"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
