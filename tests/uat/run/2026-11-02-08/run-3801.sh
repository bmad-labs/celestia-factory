#!/bin/sh
# TC-3.8-01: run the case's own blocks, then the third Given, then print what each Then asks for.
set -u
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
cd "$RUN_DIR" || exit 1
chmod +x extract-case.sh tc-3801-config-step.sh

./extract-case.sh /Users/admin/celestia-factory/tests/uat/testcases/TC-3.8-01-hook-picks-the-row-by-branch.md body > /tmp/tc-3801-body.sh
sh /tmp/tc-3801-body.sh
sh ./tc-3801-config-step.sh

echo "--- Then: the hook exits 0 and answers nothing"
cat "$RUN_DIR/evidence/tc-3801-setup.exit"
test -s "$RUN_DIR/evidence/tc-3801-setup.json"
echo "setup_stdout_empty=$?"
echo "setup_stderr_bytes=$(wc -c < "$RUN_DIR/evidence/tc-3801-setup.err" | tr -d ' ')"
echo "--- And: the branch the hook read is the setup branch"
cat "$RUN_DIR/evidence/tc-3801-branch.txt"
echo "--- Then: the hook denies the call with CF202"
grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence/tc-3801-story.json"
grep -c 'CF202' "$RUN_DIR/evidence/tc-3801-story.json"
echo "--- Then: the setup worktree's .factory-runtime/config/factory.toml is allowed"
cat "$RUN_DIR/evidence/tc-3801-setup-config.exit"
test -s "$RUN_DIR/evidence/tc-3801-setup-config.json"
echo "config_stdout_empty=$?"
echo "config_stderr_bytes=$(wc -c < "$RUN_DIR/evidence/tc-3801-setup-config.err" | tr -d ' ')"
