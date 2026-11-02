#!/bin/sh
# TC-3.8-01: the Protected Files hook picks the AD-23 row by branch.
# Preconditions: the two throwaway repos this case names, on their branches.
set -u
RUN_DIR="${RUN_DIR:-/Users/admin/celestia-factory/tests/uat/run/2026-11-02-07}"
mkdir -p "$RUN_DIR/repos" "$RUN_DIR/evidence"
for pair in "setup setup/ci-workflow" "story story/3-8-row-by-branch"; do
  set -- $pair
  rm -rf "$RUN_DIR/repos/$1"
  git init --quiet -b "$2" "$RUN_DIR/repos/$1"
done

export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export REPO="$RUN_DIR/repos/setup"
git -C "$REPO" branch --show-current > "$RUN_DIR/evidence/tc-3801-branch.txt"
python3 - "$RUN_DIR/evidence/tc-3801-setup-input.json" "$REPO" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/.github/workflows/ci.yml", "content": "on: push\n"},
}, open(sys.argv[1], "w"))
PY
FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev \
  "$FACTORY_HOME/bin/celestia-hook" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3801-setup-input.json" \
  > "$RUN_DIR/evidence/tc-3801-setup.json" 2> "$RUN_DIR/evidence/tc-3801-setup.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-3801-setup.exit"

export REPO="$RUN_DIR/repos/story"
python3 - "$RUN_DIR/evidence/tc-3801-story-input.json" "$REPO" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/.github/workflows/ci.yml", "content": "on: push\n"},
}, open(sys.argv[1], "w"))
PY
FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev \
  "$FACTORY_HOME/bin/celestia-hook" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3801-story-input.json" \
  > "$RUN_DIR/evidence/tc-3801-story.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3801-story.json"

# And: the setup worktree's `.factory-runtime/config/factory.toml` is allowed too.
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
