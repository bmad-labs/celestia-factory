#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4703-pane.txt")
DEV_PANE_ID=$(sed -n 's/^dev_pane=\([^ ]*\) dev_pid=.*/\1/p' "$RUN_DIR/evidence/tc-4703-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
mkdir -p "$RUN_DIR/evidence/diag"
cat > "$RUN_DIR/tc-4703-diag-dev.json" <<'JSON'
{"request_id": "lab-1-dev:run:4-7:validating:diag", "story_id": "4-7",
 "to": "validating", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
cat > "$RUN_DIR/tc-4703-diag-dev.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" run set < "$RUN_DIR/tc-4703-diag-dev.json" > "$RUN_DIR/evidence/diag/tc-4703-dev-first.json" 2>&1
echo "dev_first_exit=\$?" > "$RUN_DIR/evidence/diag/tc-4703-dev-first.exit"
SH
tmux -L celestia send-keys -t "$DEV_PANE_ID" "sh $RUN_DIR/tc-4703-diag-dev.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/diag/tc-4703-dev-first.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/diag/tc-4703-dev-first.exit" "$RUN_DIR/evidence/diag/tc-4703-dev-first.json"
python3 -c 'import json,sys; print("records", len([1 for l in open(sys.argv[1]) if l.strip()]))' "$STATE"
