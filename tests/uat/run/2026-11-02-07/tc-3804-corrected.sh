#!/bin/sh
# TC-3.8-04, corrected: `celestia request` takes its params as flags, so the action is `--action
# sync-staging`. The case's own line passes `sync-staging` as a positional and answers `CF101`. The
# runner is resumed first, because TC-3.8-03 left it paused.
set -u
. "$(dirname "$0")/env.sh"

"$FACTORY_HOME/bin/celestia" resume --json > "$RUN_DIR/evidence/tc-3804-resume.json" 2>&1

sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  SESSION_PID=$$ "$FACTORY_HOME/bin/celestia" request --action sync-staging \
    --request-id "dm:uat:3804" > "$RUN_DIR/evidence/tc-3804-corrected.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-3804-corrected.json"
'
