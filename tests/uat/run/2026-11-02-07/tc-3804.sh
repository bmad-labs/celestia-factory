#!/bin/sh
# TC-3.8-04: an unserved `agent.*` command answers `CF611`, never `CF999`.
set -u
. "$(dirname "$0")/env.sh"

sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  SESSION_PID=$$ "$FACTORY_HOME/bin/celestia" request sync-staging \
    --request-id "dm:uat:3804" > "$RUN_DIR/evidence/tc-3804-request.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-3804-request.json"
'
