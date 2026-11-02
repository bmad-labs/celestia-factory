#!/bin/bash
# TC-3.7-03, run verbatim from the case file.
set -u
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-03-04
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT" || exit 1
CHECKS="$RUN_DIR/evidence/tc-3703-checks.txt"
: > "$CHECKS"
check() {
  echo "### $*" | tee -a "$CHECKS"
  "$@" 2>&1 | tee -a "$CHECKS"
  echo "--- rc=$?" | tee -a "$CHECKS"
}

### Preconditions
check test -f "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py"
check ls "$RUN_DIR/evidence"
check grep -rn 'CF203' "$PROJECT_ROOT/runtime/celestia" --include='*.py'

### Given
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
mkdir -p "$FACTORY_HOME/spool" "$RUN_DIR/repos" "$RUN_DIR/evidence"
git init --quiet --initial-branch=blueprint/scope "$RUN_DIR/repos/po"
git -C "$RUN_DIR/repos/po" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "the PO worktree"
git -C "$RUN_DIR/repos/po" branch --show-current > "$RUN_DIR/evidence/tc-3703-branch.txt"
test -e "$RUN_DIR/repos/po/.ai-aftifacts/planning-artifacts/holdouts/HS-7.md"
echo "draft-exists=$?" > "$RUN_DIR/evidence/tc-3703-before.txt"
cat "$RUN_DIR/evidence/tc-3703-branch.txt" "$RUN_DIR/evidence/tc-3703-before.txt"

### When: the PO writes the draft
python3 - "$RUN_DIR/evidence/tc-3703-input.json" <<'PY'
import json, os, sys
worktree = os.environ["RUN_DIR"] + "/repos/po"
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": worktree,
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {
        "file_path": worktree + "/.ai-aftifacts/planning-artifacts/holdouts/HS-7.md",
        "content": "The refund is refused after 30 days.\n",
    },
}, open(sys.argv[1], "w"))
PY
FACTORY_HOME="$RUN_DIR/home" FACTORY_ROLE=po FACTORY_AGENT_ID=po \
  uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3703-input.json" \
  > "$RUN_DIR/evidence/tc-3703-write.json" 2> "$RUN_DIR/evidence/tc-3703-write.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-3703-write.exit"
cat "$RUN_DIR/evidence/tc-3703-write.exit"
wc -c "$RUN_DIR/evidence/tc-3703-write.json"
test -s "$FACTORY_HOME/spool/hooks.jsonl"; echo "alert-spool=$?" >> "$RUN_DIR/evidence/tc-3703-write.exit"
cat "$RUN_DIR/evidence/tc-3703-write.exit"

### Then: exit 0, no answer, no alert
check cat "$RUN_DIR/evidence/tc-3703-write.exit"
check wc -c "$RUN_DIR/evidence/tc-3703-write.json"
check cat "$RUN_DIR/evidence/tc-3703-branch.txt" "$RUN_DIR/evidence/tc-3703-before.txt"
echo "### test ! -s spool" | tee -a "$CHECKS"
test ! -s "$FACTORY_HOME/spool/hooks.jsonl"; echo "test=$?" | tee -a "$CHECKS"
check cat "$RUN_DIR/evidence/tc-3703-write.err"

### And: the PO skill still tells it not to read a draft back
check grep -n 'They are write-only for you' "$PROJECT_ROOT/skills/factory-po/SKILL.md"
check grep -c 'They are write-only for you' "$PROJECT_ROOT/skills/factory-po/SKILL.md"

### When: the PO reads it back (part 2, BLOCKED by the case)
cat > "$RUN_DIR/evidence/tc-3703-read.txt" <<'TXT'
BLOCKED: the CF203 read deny is Story 4.6 and is not built in Story 3.7.
The hook checks Write and Edit calls only (`CheckToolUseUseCase._check_write`, `request.is_write`), so a
Read is answered allow today. Do not record a pass.
TXT
cat "$RUN_DIR/evidence/tc-3703-read.txt"
# The observation behind BLOCKED: a Read of the draft on the same branch is answered allow.
python3 - "$RUN_DIR/evidence/tc-3703-read-input.json" <<'PY'
import json, os, sys
worktree = os.environ["RUN_DIR"] + "/repos/po"
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": worktree,
    "hook_event_name": "PreToolUse",
    "tool_name": "Read",
    "tool_input": {"file_path": worktree + "/.ai-aftifacts/planning-artifacts/holdouts/HS-7.md"},
}, open(sys.argv[1], "w"))
PY
FACTORY_HOME="$RUN_DIR/home" FACTORY_ROLE=po FACTORY_AGENT_ID=po \
  uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3703-read-input.json" \
  > "$RUN_DIR/evidence/tc-3703-read.json" 2> "$RUN_DIR/evidence/tc-3703-read.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-3703-read.exit"
check cat "$RUN_DIR/evidence/tc-3703-read.exit"
check wc -c "$RUN_DIR/evidence/tc-3703-read.json"

### Cleanup
rm -rf "$RUN_DIR/repos" "$RUN_DIR/home"
