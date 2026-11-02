#!/bin/sh
# TC-3.8-05: `records show --path` stops at the records bound and names the cut.
set -u
. "$(dirname "$0")/env.sh"

sh -c '
  mkdir -p "$FACTORY_HOME/gate/state/.factory/wiki"
  python3 -c "open(\"$FACTORY_HOME/gate/state/.factory/wiki/uat-big.md\", \"w\").write(\"x\" * 90000)"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  SESSION_PID=$$ "$FACTORY_HOME/bin/celestia" records show --path wiki/uat-big.md \
    > "$RUN_DIR/evidence/tc-3805-show.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-3805-show.json"
'
