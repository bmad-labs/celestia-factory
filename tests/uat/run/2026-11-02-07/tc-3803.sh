#!/bin/sh
# TC-3.8-03: `celestia status` shows the pause reason.
# Precondition correction: the case's Given needs `control.json` to exist; the runner writes it on the
# first `celestia pause`, so the real User command runs first.
set -u
. "$(dirname "$0")/env.sh"

export FACTORY_HOME="/tmp/cfuat-38/home"
"$FACTORY_HOME/bin/celestia" pause --json > "$RUN_DIR/evidence/tc-3803-pause.json" 2>&1
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-3803-default-status.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-default-status.txt"

python3 - "$FACTORY_HOME/gate/state/.factory/control.json" <<'PY'
import json, sys
document = json.load(open(sys.argv[1]))
document.update({
    "paused": True,
    "paused_at": "2026-11-02T09:00:00Z",
    "pause_reason": "The plan rate limit was reached; the Factory waits for the reset.",
})
json.dump(document, open(sys.argv[1], "w"))
PY
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-3803-status.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-status.txt"
"$FACTORY_HOME/bin/celestia" status --json > "$RUN_DIR/evidence/tc-3803-status.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-status.json"

# Given the same file holds the default reason `User asked`, the state line carries no reason.
python3 - "$FACTORY_HOME/gate/state/.factory/control.json" <<'PY'
import json, sys
document = json.load(open(sys.argv[1]))
document.update({"pause_reason": "User asked"})
json.dump(document, open(sys.argv[1], "w"))
PY
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-3803-default-reason.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3803-default-reason.txt"
