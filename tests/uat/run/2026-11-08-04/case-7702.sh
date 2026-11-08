#!/bin/bash
# TC-7.7-02. Block A/B run on one harness home; Block C restarts it fresh. Every bash block is copied
# verbatim from the case file.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-04
cd "$PROJECT_ROOT" || exit 1
set -u

echo "===== PRECONDITION ====="
test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo "harness_exit=$?"
test ! -e /tmp/cfuat-37; echo "no_scratch_exit=$?"

echo "===== GIVEN (fresh harness) ====="
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7702-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7702-harness.txt"
. "$HARNESS/env.sh"
: > "$UAT_GH_LOG"

echo "===== WHEN (Operations Director writes one Factory Wiki page and the publish lands) ====="
cat > "$RUN_DIR/evidence/tc-7702-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:stable-page", "wiki": "factory",
 "page": "testing/stable.md", "text": "# Stable page\n\nThis page does not change in this case.",
 "log_line": "testing/stable: the page the no-publish case writes"}
JSON
(
  while [ ! -e "$RUN_DIR/evidence/tc-7702-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7702-write-request.json" \
    > "$RUN_DIR/evidence/tc-7702-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7702-od-session.txt" 2>&1
printf '%s\n' "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7702-standin.txt"
: > "$RUN_DIR/evidence/tc-7702-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7702-write.json" && break
  sleep 1
done
EMPTY_DIGEST=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
for _ in $(seq 1 150); do
  PUBLISHED=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("digest") or "")' \
    "$FACTORY_HOME/registry/wiki-publish.json" 2>/dev/null || true)
  test -n "$PUBLISHED" && test "$PUBLISHED" != "$EMPTY_DIGEST" && break
  sleep 1
done
cp "$FACTORY_HOME/registry/wiki-publish.json" "$RUN_DIR/evidence/tc-7702-published-state.json"
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7702-first-create-count.txt" || true
cat "$RUN_DIR/evidence/tc-7702-published-state.json" "$RUN_DIR/evidence/tc-7702-first-create-count.txt"

echo "===== THEN (the next loop opens no PR and changes no state) ====="
BEFORE_STATE=$(shasum "$FACTORY_HOME/registry/wiki-publish.json")
BEFORE_CREATES=$(grep -c '"pr", "create"' "$UAT_GH_LOG" || true)
sleep 70
AFTER_STATE=$(shasum "$FACTORY_HOME/registry/wiki-publish.json")
AFTER_CREATES=$(grep -c '"pr", "create"' "$UAT_GH_LOG" || true)
python3 - "$BEFORE_STATE" "$AFTER_STATE" "$BEFORE_CREATES" "$AFTER_CREATES" \
  > "$RUN_DIR/evidence/tc-7702-unchanged.txt" <<'PY'
import sys
before_state, after_state, before_creates, after_creates = sys.argv[1:5]
print("state_unchanged", before_state == after_state)
print("creates_before", before_creates)
print("creates_after", after_creates)
PY
cat "$RUN_DIR/evidence/tc-7702-unchanged.txt"

echo "===== WHEN (a Lab Agent writes only the Lab Wiki) ====="
cat > "$RUN_DIR/evidence/tc-7702-lab-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki:lab-note", "wiki": "lab-1",
 "page": "testing/lab-note.md", "text": "# Lab note\n\nA Lab Wiki page, never published.",
 "log_line": "testing/lab-note: a page that stays on factory/state"}
JSON
(
  while [ ! -e "$RUN_DIR/evidence/tc-7702-lab-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7702-lab-request.json" \
    > "$RUN_DIR/evidence/tc-7702-lab-write.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-7 \
  > "$RUN_DIR/evidence/tc-7702-dev-session.txt" 2>&1
printf '%s\n' "$STANDIN_DEV" > "$RUN_DIR/evidence/tc-7702-dev-standin.txt"
: > "$RUN_DIR/evidence/tc-7702-lab-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7702-lab-write.json" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-7702-lab-write.json"

echo "===== THEN (the Lab page is on factory/state and no publish happened) ====="
sleep 70
CREATES=$(grep -c '"pr", "create"' "$UAT_GH_LOG" || true)
DIGEST=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("digest"))' \
  "$FACTORY_HOME/registry/wiki-publish.json")
PUBLISHED=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("digest"))' \
  "$RUN_DIR/evidence/tc-7702-published-state.json")
python3 - "$CREATES" "$DIGEST" "$PUBLISHED" > "$RUN_DIR/evidence/tc-7702-lab-only.txt" <<'PY'
import sys
creates, digest, published = sys.argv[1:4]
print("creates", creates)
print("digest_unchanged", digest == published)
PY
cat "$RUN_DIR/evidence/tc-7702-lab-only.txt"
LAB_WIKI="$FACTORY_HOME/gate/state/.factory/labs/lab-1/wiki"
if test -f "$LAB_WIKI/testing/lab-note.md"; then LAB_PAGE=0; else LAB_PAGE=1; fi
printf 'lab_page_exit=%s\n' "$LAB_PAGE" > "$RUN_DIR/evidence/tc-7702-lab-page.txt"
cat "$RUN_DIR/evidence/tc-7702-lab-page.txt"
grep -c 'testing/lab-note.md' "$LAB_WIKI/index.md" \
  > "$RUN_DIR/evidence/tc-7702-lab-listed.txt" || true
cat "$RUN_DIR/evidence/tc-7702-lab-listed.txt"

echo "===== WHEN (a day branch already carries a path outside factory_wiki_path) ====="
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7702-fresh.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7702-fresh.txt"
. "$HARNESS/env.sh"
: > "$UAT_GH_LOG"
DAY=$(date +%F)
STRAY="$RUN_DIR/evidence/tc-7702-stray-repo"
rm -rf "$STRAY"
git clone "$UAT_ORIGIN" "$STRAY" > "$RUN_DIR/evidence/tc-7702-clone.txt" 2>&1
git -C "$STRAY" checkout -B "wiki/$DAY" staging >> "$RUN_DIR/evidence/tc-7702-clone.txt" 2>&1
mkdir -p "$STRAY/src"
printf 'print("a stray change")\n' > "$STRAY/src/stray.py"
git -C "$STRAY" add src/stray.py >> "$RUN_DIR/evidence/tc-7702-clone.txt" 2>&1
git -C "$STRAY" -c user.name=factory -c user.email=factory@local commit -m "wiki: a stray change" \
  >> "$RUN_DIR/evidence/tc-7702-clone.txt" 2>&1
git -C "$STRAY" push origin "wiki/$DAY" >> "$RUN_DIR/evidence/tc-7702-clone.txt" 2>&1
printf 'stray_branch_exit=%s\n' "$?"
git --git-dir "$UAT_ORIGIN" rev-parse "refs/heads/wiki/$DAY" \
  > "$RUN_DIR/evidence/tc-7702-stray-head-before.txt"
cat > "$RUN_DIR/evidence/tc-7702-stray-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:stray-trigger", "wiki": "factory",
 "page": "testing/stray-trigger.md", "text": "# Stray trigger\n\nWritten so the gate cuts a publish.",
 "log_line": "testing/stray-trigger: the page that makes the gate cut"}
JSON
(
  while [ ! -e "$RUN_DIR/evidence/tc-7702-stray-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7702-stray-write-request.json" \
    > "$RUN_DIR/evidence/tc-7702-stray-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7702-od-session.txt" 2>&1
printf '%s\n' "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7702-stray-standin.txt"
: > "$RUN_DIR/evidence/tc-7702-stray-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7702-stray-write.json" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-7702-stray-write.json"

echo "===== THEN (the publish refuses with CF412, naming src/stray.py, and changes nothing) ====="
for _ in $(seq 1 150); do
  grep -q 'changes src/stray.py' "$RUN_DIR/evidence/runner.log" 2>/dev/null && break
  sleep 1
done
sleep 70
git --git-dir "$UAT_ORIGIN" rev-parse "refs/heads/wiki/$DAY" \
  > "$RUN_DIR/evidence/tc-7702-stray-head-after.txt"
git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only "wiki/$DAY" \
  > "$RUN_DIR/evidence/tc-7702-stray-branch-tree.txt"
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-7702-runner.log"
python3 - "$RUN_DIR/evidence/runner.log" "$UAT_GH_LOG" "$FACTORY_HOME/registry/wiki-publish.json" \
  "$RUN_DIR/evidence/tc-7702-stray-head-before.txt" \
  "$RUN_DIR/evidence/tc-7702-stray-head-after.txt" \
  "$RUN_DIR/evidence/tc-7702-stray-branch-tree.txt" \
  > "$RUN_DIR/evidence/tc-7702-refusal.txt" <<'PY'
import json, sys
log_path, gh_log, state_path, before_path, after_path, tree_path = sys.argv[1:7]
lines = open(log_path, errors="replace").read().splitlines()
calls = [json.loads(line) for line in open(gh_log) if line.strip()]
try:
    state = json.load(open(state_path))
except (FileNotFoundError, ValueError):
    state = {}
tree = open(tree_path).read().splitlines()
print("refusal_naming", sum("changes src/stray.py" in line for line in lines))
print("pr_create", sum(call["argv"][:2] == ["pr", "create"] for call in calls))
print(
    "check_posts",
    sum(
        call["argv"][:1] == ["api"]
        and call["argv"][1].endswith("/check-runs")
        and "--method" in call["argv"]
        for call in calls
    ),
)
print("merges", sum(call["argv"][:2] == ["pr", "merge"] for call in calls))
print("pending", "pending" in state)
print(
    "day_head_unchanged",
    open(before_path).read().strip() == open(after_path).read().strip(),
)
print("docs_wiki_on_day_branch", sum(path.startswith("docs/wiki/") for path in tree))
PY
cat "$RUN_DIR/evidence/tc-7702-refusal.txt"

echo "===== REFUSAL LINE ====="
grep 'changes src/stray.py' "$RUN_DIR/evidence/runner.log" | head -3 \
  > "$RUN_DIR/evidence/tc-7702-refusal-line.txt" || true
cat "$RUN_DIR/evidence/tc-7702-refusal-line.txt"

echo "===== CLEANUP ====="
"$HARNESS/stop-harness.sh" > "$RUN_DIR/evidence/tc-7702-cleanup.txt" 2>&1 || true
kill "$(cat "$RUN_DIR/evidence/tc-7702-standin.txt")" 2>/dev/null || true
kill "$(cat "$RUN_DIR/evidence/tc-7702-dev-standin.txt")" 2>/dev/null || true
kill "$(cat "$RUN_DIR/evidence/tc-7702-stray-standin.txt")" 2>/dev/null || true
rm -rf "$RUN_DIR/evidence/tc-7702-stray-repo"
echo cleanup_done
