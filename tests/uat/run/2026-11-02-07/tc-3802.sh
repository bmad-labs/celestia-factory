#!/bin/sh
# TC-3.8-02: a `SendMessage` addressed to a socket path is recorded (TC-2.9-01's harness).
set -u
. "$(dirname "$0")/env.sh"

sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" review-lead review-lead
  pid=$(python3 "$RUN_DIR/read-session.py" review-lead)
  python3 - "$RUN_DIR/evidence/tc-3802-input.json" "uds:/tmp/cc-socks/$pid.sock" <<PY
import json, sys
json.dump(
    {
        "session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e",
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
  cp "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl" \
    "$RUN_DIR/evidence/tc-3802-dm.jsonl"
'
echo "case_exit=$?" > "$RUN_DIR/evidence/tc-3802-du1.exit"

# Given an address whose pid names no session.
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" review-lead review-lead
  python3 - "$RUN_DIR/evidence/tc-3802-unknown-input.json" "uds:/tmp/cc-socks/99999.sock" <<PY
import json, sys
json.dump(
    {
        "session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e",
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
'
echo "case_exit=$?" > "$RUN_DIR/evidence/tc-3802-unknown.exit"
