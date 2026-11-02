#!/bin/bash
# TC-3.7-03, run verbatim from the case file.
set -u
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-03-06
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
echo "### grep -rn CF203 | grep -vc error_codes.py" | tee -a "$CHECKS"
grep -rn 'CF203' "$PROJECT_ROOT/runtime/celestia" --include='*.py' | grep -vc 'error_codes.py' | tee -a "$CHECKS"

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

### Then: the branch and the missing draft
check cat "$RUN_DIR/evidence/tc-3703-branch.txt"
check cat "$RUN_DIR/evidence/tc-3703-before.txt"

### When: the PO writes the draft on blueprint/scope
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

### Then: exit 0, empty answer, no alert
check cat "$RUN_DIR/evidence/tc-3703-write.exit"
check wc -c "$RUN_DIR/evidence/tc-3703-write.json"
echo "### test ! -s spool" | tee -a "$CHECKS"
test ! -s "$FACTORY_HOME/spool/hooks.jsonl"; echo "test=$?" | tee -a "$CHECKS"
check cat "$RUN_DIR/evidence/tc-3703-write.err"

### Given: the same draft path in a story/1-1-x worktree
git init --quiet --initial-branch=story/1-1-x "$RUN_DIR/repos/story"
git -C "$RUN_DIR/repos/story" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "a Story worktree"
git -C "$RUN_DIR/repos/story" branch --show-current > "$RUN_DIR/evidence/tc-3703-story-branch.txt"
for role in dev po; do
  python3 - "$RUN_DIR/evidence/tc-3703-$role-input.json" "$RUN_DIR/repos/story" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/.ai-aftifacts/planning-artifacts/holdouts/HS-7.md"},
}, open(sys.argv[1], "w"))
PY
done
cat "$RUN_DIR/evidence/tc-3703-story-branch.txt"

### Then: the Story worktree branch
check cat "$RUN_DIR/evidence/tc-3703-story-branch.txt"

### When: the Dev Agent then the PO Agent writes the draft there
for role in dev po; do
  FACTORY_HOME="$RUN_DIR/home" FACTORY_ROLE=$role FACTORY_AGENT_ID=$role \
    uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" pre-tool-use \
    < "$RUN_DIR/evidence/tc-3703-$role-input.json" \
    > "$RUN_DIR/evidence/tc-3703-$role.json" 2> "$RUN_DIR/evidence/tc-3703-$role.err"
  echo "$role exit=$?" >> "$RUN_DIR/evidence/tc-3703-story.exit"
done
cat "$RUN_DIR/evidence/tc-3703-story.exit"
grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3703-dev.json "$RUN_DIR/evidence"/tc-3703-po.json
grep -c 'CF202' "$RUN_DIR/evidence"/tc-3703-dev.json "$RUN_DIR/evidence"/tc-3703-po.json

### Then: verify the two Story-branch controls one by one
check cat "$RUN_DIR/evidence/tc-3703-story.exit"
check grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence/tc-3703-dev.json"
check grep -c 'CF202' "$RUN_DIR/evidence/tc-3703-dev.json"
check cat "$RUN_DIR/evidence/tc-3703-dev.json"
check grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence/tc-3703-po.json"
check grep -c 'CF202' "$RUN_DIR/evidence/tc-3703-po.json"
check cat "$RUN_DIR/evidence/tc-3703-po.json"
check cat "$RUN_DIR/evidence/tc-3703-po.err"

### When: the PO reads it back (part 2, BLOCKED by the case)
cat > "$RUN_DIR/evidence/tc-3703-read.txt" <<'TXT'
BLOCKED: the CF203 read deny is Story 4.6 and is not built in Story 3.7.
The hook checks Write and Edit calls only (`CheckToolUseUseCase._check_write`, `request.is_write`), so a
Read is answered allow today. Do not record a pass.
TXT
cat "$RUN_DIR/evidence/tc-3703-read.txt"

### Then: the PO's skill still tells it not to read a draft back
check grep -c 'They are write-only for you' "$PROJECT_ROOT/skills/factory-po/SKILL.md"
check grep -n 'They are write-only for you' "$PROJECT_ROOT/skills/factory-po/SKILL.md"

### Cleanup
rm -rf "$RUN_DIR/repos" "$RUN_DIR/home"
