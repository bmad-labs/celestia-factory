export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
security delete-generic-password -s celestia.acme-uat37.app-env -a UAT_APP_SECRET > /dev/null 2>&1 || true
rm -f "$RUN_DIR/tc-4708-loader.py"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
