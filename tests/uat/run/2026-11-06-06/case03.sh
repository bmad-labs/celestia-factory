#!/bin/bash
set -uo pipefail
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6207/tc-6203
mkdir -p "$RUN_DIR/evidence"
cd "$PROJECT_ROOT"
E="$RUN_DIR/evidence"

# ---------------- Given ----------------
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6203-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 - "$UAT_GH_STATE" <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
state["issues"] = [
    {"number": 63, "url": "https://github.com/acme/uat37/issues/63",
     "title": "The login page is blank", "createdAt": "2026-11-06T08:00:00Z",
     "author": {"login": "octocat"},
     "body": "The login page is blank after a wrong password."},
]
pathlib.Path(sys.argv[1]).write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6203-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6203-session.txt"

echo "CHECK deployed_exit_0 $(grep -c 'deployed_exit=0' "$E/tc-6203-harness.txt")"
echo "--- issue seeded"; python3 -c 'import json;print(json.dumps(json.load(open("/tmp/cfuat-37/gh-state.json"))["issues"], indent=2))'

# ---------------- When 1: the DM reports the merged fix ----------------
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-6203-comment.json"
{"request_id": "delivery-manager:comment:issue-63:6-2:1", "target": "issue", "number": 63, "text": "The blank login page is fixed on staging. A wrong password now shows an error and the page stays. To check it, open /login on staging and try any wrong password."}
JSON
python3 - "$RUN_DIR/evidence/tc-6203-comment.json" "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6203-report.txt" 2>&1 <<'PY'
import json, pathlib, sys
answer = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
state = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
issue = state["issues"][0]
comments = state["comments"].get("63", [])
print("status", answer.get("status"))
print("comment_id", answer.get("data", {}).get("comment_id"))
print("comments", len(comments))
print("says_fixed", "is fixed on staging" in comments[0]["body"] if comments else False)
print("says_check", "open /login on staging" in comments[0]["body"] if comments else False)
print("open", "state" not in issue or issue["state"] != "CLOSED")
print("marker", "<!-- factory-agent=delivery-manager;" in comments[0]["body"] if comments else False)
PY
cat "$RUN_DIR/evidence/tc-6203-report.txt"
grep '"issue", "comment"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-6203-comment-call.jsonl"
cat "$RUN_DIR/evidence/tc-6203-comment-call.jsonl"

echo "--- raw answer"; cat "$E/tc-6203-comment.json"; echo
echo "--- comment body"; python3 -c 'import json;print(json.load(open("/tmp/cfuat-37/gh-state.json"))["comments"]["63"][0]["body"])'
echo "CHECK answer_status_ok $(grep -c '^status ok$' "$E/tc-6203-report.txt")"
echo "CHECK answer_comment_id $(grep -c '^comment_id [0-9]\+$' "$E/tc-6203-report.txt")"
echo "CHECK exactly_one_comment $(grep -c '^comments 1$' "$E/tc-6203-report.txt")"
echo "CHECK says_fixed $(grep -c '^says_fixed True$' "$E/tc-6203-report.txt")"
echo "CHECK says_check $(grep -c '^says_check True$' "$E/tc-6203-report.txt")"
echo "CHECK marker $(grep -c '^marker True$' "$E/tc-6203-report.txt")"
echo "CHECK issue_open $(grep -c '^open True$' "$E/tc-6203-report.txt")"
echo "CHECK call_issue_comment_63 $(grep -c '"issue", "comment", "63"' "$E/tc-6203-comment-call.jsonl")"

# ---------------- When 2: the same request id answers again ----------------
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-6203-comment-again.json"
{"request_id": "delivery-manager:comment:issue-63:6-2:1", "target": "issue", "number": 63, "text": "The blank login page is fixed on staging. A wrong password now shows an error and the page stays. To check it, open /login on staging and try any wrong password."}
JSON
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6203-count-again.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
print("comments", len(state["comments"].get("63", [])))
PY
cat "$RUN_DIR/evidence/tc-6203-comment-again.json" "$RUN_DIR/evidence/tc-6203-count-again.txt"

echo "CHECK still_one_comment $(grep -c '^comments 1$' "$E/tc-6203-count-again.txt")"

# ---------------- When 3: the DM tries to close the User's issue ----------------
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
{ grep -c '"issue", "close"' "$UAT_GH_LOG" || true; } > "$RUN_DIR/evidence/tc-6203-close-before.txt"
set +e
celestia issue close 63 > "$RUN_DIR/evidence/tc-6203-close.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-6203-close.json"
set -e
{ grep -c '"issue", "close"' "$UAT_GH_LOG" || true; } > "$RUN_DIR/evidence/tc-6203-close-after.txt"
cat "$RUN_DIR/evidence/tc-6203-close.json"

echo "--- close before/after"; cat "$E/tc-6203-close-before.txt" "$E/tc-6203-close-after.txt"
echo "CHECK close_exit_2 $(tail -1 "$E/tc-6203-close.json" | grep -c '^exit=2$')"
echo "CHECK close_invalid_choice $(head -1 "$E/tc-6203-close.json" | grep -c "invalid choice: 'issue'")"
echo "--- close diff"; diff "$E/tc-6203-close-before.txt" "$E/tc-6203-close-after.txt"; echo "diff_exit=$?"

# ---------------- Evidence snapshot ----------------
SNAP="$E/state"; mkdir -p "$SNAP"
cp /tmp/cfuat-37/gh-state.json "$SNAP/" 2>/dev/null
cp "$FACTORY_HOME/registry/runtime.json" "$SNAP/" 2>/dev/null
cp "$FACTORY_HOME/gate/state/.factory/github-watch.json" "$SNAP/" 2>/dev/null
echo "--- gh call log is $UAT_GH_LOG ($(wc -l < "$UAT_GH_LOG" | tr -d ' ') lines)"
echo "--- gh calls naming comment/close"
grep -E '"(comment|close)"' "$UAT_GH_LOG" || echo "none"

# ---------------- Cleanup ----------------
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "CASE03_DONE"
