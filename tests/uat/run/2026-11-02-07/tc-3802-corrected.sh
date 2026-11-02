#!/bin/sh
# TC-3.8-02, corrected: the calling shell is the Delivery Manager and a second live process is the
# review-lead session whose pid the address names. The case's own text registers the receiver's shell as
# the caller and hardcodes a foreign session id, so the runner refuses the report (see summary.md).
set -u
. "$(dirname "$0")/env.sh"

sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  sleep 60 &
  receiver=$!
  SESSION_PID=$receiver python3 "$RUN_DIR/write-session.py" review-lead review-lead
  pid=$(python3 "$RUN_DIR/read-session.py" review-lead)
  sid=$(python3 "$RUN_DIR/read-session.py" delivery-manager session_id)
  python3 - "$RUN_DIR/evidence/tc-3802-input.json" "uds:/tmp/cc-socks/$pid.sock" "$sid" <<PY
import json, sys
json.dump(
    {
        "session_id": sys.argv[3],
        "cwd": "/tmp/cfuat-38",
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": sys.argv[2], "message": "PR 42 is ready at 3f9a1c2"},
    },
    open(sys.argv[1], "w"),
)
PY
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use \
    < "$RUN_DIR/evidence/tc-3802-input.json" \
    > "$RUN_DIR/evidence/tc-3802-hook.json" 2> "$RUN_DIR/evidence/tc-3802-hook.err"
  echo "hook_exit=$?" > "$RUN_DIR/evidence/tc-3802-hook.exit"
  cp "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl" \
    "$RUN_DIR/evidence/tc-3802-dm.jsonl"
  kill "$receiver" 2>/dev/null
'
echo "case_exit=$?" > "$RUN_DIR/evidence/tc-3802-correction.exit"

# Given an address whose pid names no session.
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  sid=$(python3 "$RUN_DIR/read-session.py" delivery-manager session_id)
  python3 - "$RUN_DIR/evidence/tc-3802-unknown-input.json" "uds:/tmp/cc-socks/99999.sock" "$sid" <<PY
import json, sys
json.dump(
    {
        "session_id": sys.argv[3],
        "cwd": "/tmp/cfuat-38",
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": sys.argv[2], "message": "this should not be recorded"},
    },
    open(sys.argv[1], "w"),
)
PY
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use \
    < "$RUN_DIR/evidence/tc-3802-unknown-input.json" \
    > "$RUN_DIR/evidence/tc-3802-unknown-hook.json" 2> "$RUN_DIR/evidence/tc-3802-unknown-hook.err"
  echo "hook_exit=$?" > "$RUN_DIR/evidence/tc-3802-unknown.exit"
'
