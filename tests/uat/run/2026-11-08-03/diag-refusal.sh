#!/bin/bash
# DIAGNOSTIC, not a case. It re-reads the refusal message Block C of TC-7.7-02 counts, because the next
# harness start overwrote `evidence/runner.log`. The block below is Block C of the case, unchanged.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-03
cd "$PROJECT_ROOT" || exit 1
set -u
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"

"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/diag-refusal-harness.txt" 2>&1
cat "$RUN_DIR/evidence/diag-refusal-harness.txt"
. "$HARNESS/env.sh"
: > "$UAT_GH_LOG"
DAY=$(date +%F)
STRAY=/tmp/cfuat-37-stray
rm -rf "$STRAY"
git clone "$UAT_ORIGIN" "$STRAY" >/dev/null 2>&1
git -C "$STRAY" checkout -B "wiki/$DAY" staging >/dev/null 2>&1
mkdir -p "$STRAY/src"
printf 'print("a stray change")\n' > "$STRAY/src/stray.py"
git -C "$STRAY" add src/stray.py >/dev/null 2>&1
git -C "$STRAY" -c user.name=factory -c user.email=factory@local commit -m "wiki: a stray change" >/dev/null 2>&1
git -C "$STRAY" push origin "wiki/$DAY" >/dev/null 2>&1
git --git-dir "$UAT_ORIGIN" rev-parse "refs/heads/wiki/$DAY" > "$RUN_DIR/evidence/diag-refusal-head-before.txt"

cat > /tmp/diag-refusal-request.json <<'JSON'
{"request_id": "operations-director:wiki:diag-stray", "wiki": "factory",
 "page": "testing/diag-stray.md", "text": "# Diag stray\n\nWritten so the gate cuts a publish.",
 "log_line": "testing/diag-stray: the diagnostic page"}
JSON
(
  while [ ! -e /tmp/diag-refusal-go ]; do sleep 1; done
  celestia wiki write < /tmp/diag-refusal-request.json > "$RUN_DIR/evidence/diag-refusal-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" >/dev/null 2>&1
: > /tmp/diag-refusal-go
for _ in $(seq 1 60); do test -s "$RUN_DIR/evidence/diag-refusal-write.json" && break; sleep 1; done
cat "$RUN_DIR/evidence/diag-refusal-write.json"

for _ in $(seq 1 150); do
  grep -q 'changes src/stray.py' "$RUN_DIR/evidence/runner.log" 2>/dev/null && break
  sleep 1
done
grep 'changes src/stray.py' "$RUN_DIR/evidence/runner.log" > "$RUN_DIR/evidence/diag-refusal-line.txt" 2>&1 || true
cat "$RUN_DIR/evidence/diag-refusal-line.txt"
grep -c 'changes src/stray.py' "$RUN_DIR/evidence/runner.log" > "$RUN_DIR/evidence/diag-refusal-count.txt" 2>&1 || true
cat "$RUN_DIR/evidence/diag-refusal-count.txt"
sleep 70
git --git-dir "$UAT_ORIGIN" rev-parse "refs/heads/wiki/$DAY" > "$RUN_DIR/evidence/diag-refusal-head-after.txt"
git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only "wiki/$DAY" > "$RUN_DIR/evidence/diag-refusal-tree.txt"
python3 - "$RUN_DIR/evidence/diag-refusal-head-before.txt" "$RUN_DIR/evidence/diag-refusal-head-after.txt" \
  "$RUN_DIR/evidence/diag-refusal-tree.txt" "$UAT_GH_LOG" "$FACTORY_HOME/registry/wiki-publish.json" \
  > "$RUN_DIR/evidence/diag-refusal-facts.txt" <<'PY'
import json, sys
before, after, tree_path, gh_log, state_path = sys.argv[1:6]
tree = open(tree_path).read().splitlines()
calls = [json.loads(line) for line in open(gh_log) if line.strip()]
state = json.load(open(state_path)) if __import__("os").path.exists(state_path) else {}
print("day_head_unchanged", open(before).read().strip() == open(after).read().strip())
print("docs_wiki_on_day_branch", sum(path.startswith("docs/wiki/") for path in tree))
print("pr_create", sum(call["argv"][:2] == ["pr", "create"] for call in calls))
print("check_posts", sum(call["argv"][:1] == ["api"] and call["argv"][1].endswith("/check-runs") and "--method" in call["argv"] for call in calls))
print("merges", sum(call["argv"][:2] == ["pr", "merge"] for call in calls))
print("pending", "pending" in state)
PY
cat "$RUN_DIR/evidence/diag-refusal-facts.txt"

"$HARNESS/stop-harness.sh" > "$RUN_DIR/evidence/diag-refusal-cleanup.txt" 2>&1 || true
kill "$STANDIN_OD" 2>/dev/null || true
rm -rf "$STRAY" /tmp/diag-refusal-go
echo cleanup_done
