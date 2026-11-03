#!/bin/sh
set -u
export RUN_DIR=/tmp/cfuat-run/2026-11-03-08
export PROJECT_ROOT=/Users/admin/celestia-factory
cd "$PROJECT_ROOT" || exit 1

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4106-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
  agents) exec python3 "{harness}/claude-stand-in.py" "$@" ;;
esac
exec sleep 3600
''')
path.chmod(0o755)
print("stand-in written:", path)
PY
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4106-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:epic-1", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}
JSON
cat "$RUN_DIR/evidence/tc-4106-create.json"
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/general.jsonl" \
  "$RUN_DIR/evidence/tc-4106-channel.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-4106-channel.jsonl"
test -e "$FACTORY_HOME/gate/state/.factory/channels/lab-1-general.jsonl"
echo "shared-folder-exit=$?" > "$RUN_DIR/evidence/tc-4106-shared-folder.txt"
cat "$RUN_DIR/evidence/tc-4106-shared-folder.txt"
git -C "$FACTORY_HOME/work" worktree list --porcelain > "$RUN_DIR/evidence/tc-4106-worktrees.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-worktrees.txt"
test -f "$FACTORY_HOME/work/lab-1/validator/.git"
echo "dot-git-file-exit=$?" > "$RUN_DIR/evidence/tc-4106-dot-git.txt"
cat "$RUN_DIR/evidence/tc-4106-dot-git.txt"
git -C "$FACTORY_HOME/work/lab-1/validator" rev-parse --abbrev-ref HEAD \
  > "$RUN_DIR/evidence/tc-4106-branch.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-branch.txt"
git -C "$FACTORY_HOME/work/lab-1/validator" rev-parse HEAD \
  > "$RUN_DIR/evidence/tc-4106-worktree-head.txt" 2>&1
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-4106-staging-head.txt"
# The work clone's own idea of `origin/staging`: a worktree at a different commit than `origin` holds
# means the clone never fetched, which is the mechanism the failing assertion below must name.
git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging \
  > "$RUN_DIR/evidence/tc-4106-work-clone-origin-staging.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-worktree-head.txt" "$RUN_DIR/evidence/tc-4106-staging-head.txt" \
  "$RUN_DIR/evidence/tc-4106-work-clone-origin-staging.txt"

echo "=== CHECK 1 create answer state"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"])' "$RUN_DIR/evidence/tc-4106-create.json"
echo "=== CHECK 2 channel header"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["kind"], r["channel"], r["owner"], r["visibility"])' "$RUN_DIR/evidence/tc-4106-channel.jsonl"
echo "=== CHECK 3 channel members"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["members"])' "$RUN_DIR/evidence/tc-4106-channel.jsonl"
echo "=== CHECK 4 no shared channel file"
cat "$RUN_DIR/evidence/tc-4106-shared-folder.txt"
echo "=== CHECK 5 worktree registered"
grep -c '/tmp/cfuat-37/home/work/lab-1/validator' "$RUN_DIR/evidence/tc-4106-worktrees.txt"
echo "=== CHECK 6 is a worktree"
cat "$RUN_DIR/evidence/tc-4106-dot-git.txt"
echo "=== CHECK 7 detached HEAD"
cat "$RUN_DIR/evidence/tc-4106-branch.txt"
echo "=== CHECK 8 head equals origin staging"
diff "$RUN_DIR/evidence/tc-4106-worktree-head.txt" "$RUN_DIR/evidence/tc-4106-staging-head.txt"; echo $?

echo "=== CLEANUP"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
