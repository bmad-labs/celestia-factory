#!/bin/bash
# TC-3.4-03, the case's blocks as written. Only the harness variables the case assumes are set here.
export RUN_DIR="$HOME/celestia-factory/tests/uat/run/2026-11-02-06"
export PROJECT_ROOT="$HOME/celestia-factory"
# A non-interactive SSH shell starts with /usr/bin:/bin:/usr/sbin:/sbin, so Homebrew's `uv` is absent.
# This is the harness PATH (AGENTS.md section 15's toolchain), not part of the case text.
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
set -o pipefail

echo "=== Preconditions"
export FACTORY_HOME=/tmp/cfuat-34/home
test -S "$FACTORY_HOME/registry/runner.sock" && echo socket-yes || echo socket-NO
test -d "$FACTORY_HOME/work/.git" && echo work-clone
git -C "$FACTORY_HOME/work" worktree list
git -C "$FACTORY_HOME/work" worktree list | grep -c 'story-3-4'

echo "=== When: a setup PR with its Story id"
. "$RUN_DIR/env.sh"
mkdir -p "$FACTORY_HOME/work/lab-1"
git -C "$FACTORY_HOME/work" worktree add -q -B story/3-4-setup \
  "$FACTORY_HOME/work/lab-1/story-3-4" origin/staging
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab 1 Dev" >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3403-setup-pr.json"
{"request_id": "lab-1-dev:pr:3-4", "kind": "setup", "branch": "story/3-4-setup", "title": "3-4: set the app start command", "summary": "The app starts with one command, so the App Validator can use it.", "body": "## Built\nCI, the PR template and the start command.", "story_id": "3-4"}
JSON
cat "$RUN_DIR/evidence/tc-3403-setup-pr.json"
grep '"story/3-4-setup"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"
cat "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"

echo "=== Then: the gh call and the body marker"
grep -o -- '--base main' "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"
grep -o 'key=pr:3-4:' "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"

echo "=== When: a setup PR with no story_id"
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab 1 Dev" >/dev/null
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-creates-before.txt"
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3403-no-story.json"
{"request_id": "lab-1-dev:pr:3-4-no-story", "kind": "setup", "branch": "story/3-4-setup", "title": "3-4: set the app start command", "summary": "The app starts with one command.", "body": "## Built\nCI."}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3403-no-story.json"
cat "$RUN_DIR/evidence/tc-3403-no-story.json"
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-creates-after.txt"

echo "=== Then: no pr create reached GitHub"
diff "$RUN_DIR/evidence/tc-3403-creates-before.txt" "$RUN_DIR/evidence/tc-3403-creates-after.txt"
echo "diff_exit=$?"

echo "=== Cleanup"
git -C "$FACTORY_HOME/work" worktree remove --force "$FACTORY_HOME/work/lab-1/story-3-4"
