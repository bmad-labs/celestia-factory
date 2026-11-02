#!/bin/sh
# Put the guest's installed Factory home back on the deploy it ran before the run,
# and start the runner that served it again.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
cd "$RUN_DIR" || exit 1

launchctl bootout gui/501/dev.celestia.bmad-labs-celestia-factory-test.runner 2>/dev/null || true
sleep 2
pgrep -fl runner_app.py || echo "runner stopped"

sh "$RUN_DIR/extract-case.sh" /Users/admin/celestia-factory/tests/uat/testcases/TC-3.8-01-hook-picks-the-row-by-branch.md cleanup > /tmp/tc-3801-cleanup.sh
sh /tmp/tc-3801-cleanup.sh
echo "repos_left=$(ls "$RUN_DIR/repos" 2>/dev/null | wc -l | tr -d ' ')"

OLD=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$RUN_DIR/evidence/installed-runtime-before.json")
echo "restoring deploy $OLD"
uv run --no-project --with jsonschema --with pyyaml python restore-runtime.py "$OLD"
cat "$HOME/.celestia/bmad-labs-celestia-factory-test/registry/runtime.json" > "$RUN_DIR/evidence/installed-runtime-after.json"
cat "$RUN_DIR/evidence/installed-runtime-after.json"
echo "--- runtime folders"
ls "$HOME/.celestia/bmad-labs-celestia-factory-test/runtime"
echo "--- shim"
cat "$HOME/.celestia/bmad-labs-celestia-factory-test/bin/celestia-hook"

launchctl bootstrap gui/501 "$HOME/Library/LaunchAgents/dev.celestia.bmad-labs-celestia-factory-test.runner.plist"
sleep 8
echo "--- runner back"
pgrep -fl runner_app.py
launchctl list | grep celestia || true
cat "$HOME/.celestia/bmad-labs-celestia-factory-test/registry/runtime.json"
