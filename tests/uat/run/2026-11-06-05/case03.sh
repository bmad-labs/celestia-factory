#!/bin/bash
set -u
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6206/tc-6203
mkdir -p "$RUN_DIR/evidence"
cd "$PROJECT_ROOT"

# ---------------- Given (case block, verbatim) ----------------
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

E="$RUN_DIR/evidence"
echo "CHECK g_regex_deployed_exit_0 $(grep -c 'deployed_exit=0' "$E/tc-6203-harness.txt")"

# ---------------- When 1 (case block, verbatim) ----------------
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

echo "CHECK status_ok $(grep -c '^status ok$' "$E/tc-6203-report.txt")"
echo "CHECK comment_id_number $(grep -c '^comment_id [0-9]\+$' "$E/tc-6203-report.txt")"
echo "CHECK one_comment $(grep -c '^comments 1$' "$E/tc-6203-report.txt")"
echo "CHECK says_fixed $(grep -c '^says_fixed True$' "$E/tc-6203-report.txt")"
echo "CHECK says_check $(grep -c '^says_check True$' "$E/tc-6203-report.txt")"
echo "CHECK marker $(grep -c '^marker True$' "$E/tc-6203-report.txt")"
echo "CHECK still_open $(grep -c '^open True$' "$E/tc-6203-report.txt")"
echo "CHECK call_issue_comment_63 $(grep -c '"issue", "comment", "63"' "$E/tc-6203-comment-call.jsonl")"

# ---------------- When 2 (case block, verbatim) ----------------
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

# ---------------- When 3 (case block, verbatim, own shell as in the case) ----------------
(
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
grep -c '"issue", "close"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-6203-close-before.txt"
set +e
celestia issue close 63 > "$RUN_DIR/evidence/tc-6203-close.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-6203-close.json"
set -e
grep -c '"issue", "close"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-6203-close-after.txt"
cat "$RUN_DIR/evidence/tc-6203-close.json"
)
echo "CHECK block3_exit $?"
cat "$E/tc-6203-close.json"
echo "CHECK close_before $(cat "$E/tc-6203-close-before.txt")"
echo "CHECK close_after $(cat "$E/tc-6203-close-after.txt" 2>/dev/null || echo MISSING)"
echo "CHECK close_exit_2 $(tail -1 "$E/tc-6203-close.json")"
echo "CHECK close_names_invalid_choice $(head -1 "$E/tc-6203-close.json" | grep -c "invalid choice: 'issue'")"
echo "CHECK no_close_call $(diff "$E/tc-6203-close-before.txt" "$E/tc-6203-close-after.txt" >/dev/null; echo $?)"

SNAP="$RUN_DIR/evidence/state"; mkdir -p "$SNAP"
cp /tmp/cfuat-37/gh-state.json "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/gate/state/.factory/github-watch.json "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/gate/state/.factory/agents/delivery-manager/inbox.jsonl "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/work/po/.ai-aftifacts/implementation-artifacts/factory-plan.yaml "$SNAP/" 2>/dev/null

# ---------------- Cleanup (case block, verbatim) ----------------
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "CASE03_DONE"
