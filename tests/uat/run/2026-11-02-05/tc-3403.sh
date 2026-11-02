#!/bin/bash
# TC-3.4-03 as written, on the scratch home and the stand-in gh (TC-2.11-02's harness).
set +e
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
export RUN_DIR="$HOME/uat/run/2026-11-02-05"
export PROJECT_ROOT="$HOME/celestia-factory"
. "$RUN_DIR/env.sh"

echo "=== PRECONDITIONS"
test -S "$FACTORY_HOME/registry/runner.sock" && echo runner-socket
test -d "$FACTORY_HOME/work/.git" && echo work-clone

echo "=== WHEN: a setup PR with its Story id"
mkdir -p "$FACTORY_HOME/work/lab-1"
git -C "$FACTORY_HOME/work" worktree add -q -B story/3-4-setup \
  "$FACTORY_HOME/work/lab-1/story-3-4" origin/staging
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab 1 Dev" >/dev/null
echo "worktrees: $(git -C "$FACTORY_HOME/work" worktree list | grep -c 'story-3-4')"
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3403-setup-pr.json"
{"request_id": "lab-1-dev:pr:3-4", "kind": "setup", "branch": "story/3-4-setup", "title": "3-4: set the app start command", "summary": "The app starts with one command, so the App Validator can use it.", "body": "## Built\nCI, the PR template and the start command.", "story_id": "3-4"}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3403-setup-pr.json"
cat "$RUN_DIR/evidence/tc-3403-setup-pr.json"
grep '"story/3-4-setup"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"
cat "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"

echo "=== WHEN: a setup PR with no Story id"
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab 1 Dev" >/dev/null
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-creates-before.txt"
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3403-no-story.json"
{"request_id": "lab-1-dev:pr:3-4-no-story", "kind": "setup", "branch": "story/3-4-setup", "title": "3-4: set the app start command", "summary": "The app starts with one command.", "body": "## Built\nCI."}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3403-no-story.json"
cat "$RUN_DIR/evidence/tc-3403-no-story.json"
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-creates-after.txt"

echo "=== THEN: no new pr create"
diff "$RUN_DIR/evidence/tc-3403-creates-before.txt" "$RUN_DIR/evidence/tc-3403-creates-after.txt" && echo no-new-create

echo "=== CLEANUP"
git -C "$FACTORY_HOME/work" worktree remove --force "$FACTORY_HOME/work/lab-1/story-3-4" && echo worktree-removed
