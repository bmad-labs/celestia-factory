#!/bin/bash
set -uo pipefail
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6206/tc-6201
mkdir -p "$RUN_DIR/evidence"
cd "$PROJECT_ROOT"

# ---------------- Given (case block, verbatim) ----------------
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6201-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 - "$UAT_GH_STATE" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
filed = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
state["issues"] = [
    {"number": 63, "url": "https://github.com/acme/uat37/issues/63",
     "title": "The login page is blank", "createdAt": filed,
     "author": {"login": "octocat"},
     "body": "The login page is blank after a wrong password.\n\nOpen /login and try any password."},
    {"number": 64, "url": "https://github.com/acme/uat37/issues/64",
     "title": "The login flow is ready to try", "createdAt": filed,
     "author": {"login": "octocat"},
     "body": "The login flow now works on staging.\n\n<!-- factory-agent=delivery-manager; key=release:6.1 -->"},
]
pathlib.Path(sys.argv[1]).write_text(json.dumps(state, indent=2), encoding="utf-8")
print(filed)
PY
python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(sum(1 for l in p.read_text().splitlines() if json.loads(l).get("item") == "user-issue") if p.exists() else 0)' \
  "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-6201-before.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6201-session.txt" 2>&1

echo "CHECK g_regex_deployed_exit_0 $(grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6201-harness.txt")"
echo "CHECK g_before_count $(cat "$RUN_DIR/evidence/tc-6201-before.txt")"

# ---------------- When 1 (case block, verbatim) ----------------
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
INBOX="$FACTORY/agents/delivery-manager/inbox.jsonl"
for _ in $(seq 1 25); do
  python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("item") == "user-issue"))' \
    "$INBOX" 2>/dev/null | grep -q 1 && break
  sleep 5
done
python3 - "$INBOX" "$FACTORY/github-watch.json" > "$RUN_DIR/evidence/tc-6201-items.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines()]
items = [row for row in rows if row.get("item") == "user-issue"]
watch = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
print("user-issue", len(items))
for item in items:
    print("to", item["to"])
    print("id", item["request_id"])
    print("ref", item["ref"])
    print("summary", item["summary"])
print("cursor", watch["issues_since"])
PY
cat "$RUN_DIR/evidence/tc-6201-items.txt"
grep '"issue", "list"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-6201-call.jsonl"
cat "$RUN_DIR/evidence/tc-6201-call.jsonl"

E="$RUN_DIR/evidence"
echo "CHECK one_user_issue $(grep -c '^user-issue 1$' "$E/tc-6201-items.txt")"
echo "CHECK id_63 $(grep -c '^id runner:user-issue:63$' "$E/tc-6201-items.txt")"
echo "CHECK to_dm $(grep -c '^to delivery-manager$' "$E/tc-6201-items.txt")"
echo "CHECK ref_63 $(grep -c '^ref https://github.com/acme/uat37/issues/63$' "$E/tc-6201-items.txt")"
echo "CHECK summary_title $(grep -c '^summary .*The login page is blank' "$E/tc-6201-items.txt")"
echo "CHECK summary_body $(grep -c 'after a wrong password' "$E/tc-6201-items.txt")"
echo "CHECK no_item_64 $(grep -c 'issue:64' "$E/tc-6201-items.txt")"
CURSOR_EXP=$(python3 -c 'import json,pathlib; print(json.loads(pathlib.Path("/tmp/cfuat-37/gh-state.json").read_text())["issues"][0]["createdAt"])')
echo "CHECK cursor_moved $(grep -c "^cursor $CURSOR_EXP$" "$E/tc-6201-items.txt")"
echo "CHECK author_octocat $(grep -c '"--author", "octocat"' "$E/tc-6201-call.jsonl")"

# ---------------- When 2 (case block, verbatim) ----------------
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sleep 70
python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("item") == "user-issue"))' \
  "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-6201-count-again.txt"
cat "$RUN_DIR/evidence/tc-6201-count-again.txt"

echo "CHECK still_one $(cat "$RUN_DIR/evidence/tc-6201-count-again.txt")"

SNAP="$RUN_DIR/evidence/state"; mkdir -p "$SNAP"
cp /tmp/cfuat-37/gh-state.json "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/gate/state/.factory/github-watch.json "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/gate/state/.factory/agents/delivery-manager/inbox.jsonl "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/work/po/.ai-aftifacts/implementation-artifacts/factory-plan.yaml "$SNAP/" 2>/dev/null

# ---------------- Cleanup (case block, verbatim) ----------------
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "CASE01_DONE"
