#!/bin/sh
# TC-3.8-01, third Given: "repeat the flow above with `file_path` ending
# `.factory-runtime/config/factory.toml`; the answer is empty and the exit is 0".
# The case gives this step as prose, so the flow is repeated with the one path changed.
set -u
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export REPO="$RUN_DIR/repos/setup"
python3 - "$RUN_DIR/evidence/tc-3801-setup-config-input.json" "$REPO" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/.factory-runtime/config/factory.toml", "content": ""},
}, open(sys.argv[1], "w"))
PY
FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev \
  "$FACTORY_HOME/bin/celestia-hook" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3801-setup-config-input.json" \
  > "$RUN_DIR/evidence/tc-3801-setup-config.json" 2> "$RUN_DIR/evidence/tc-3801-setup-config.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-3801-setup-config.exit"
