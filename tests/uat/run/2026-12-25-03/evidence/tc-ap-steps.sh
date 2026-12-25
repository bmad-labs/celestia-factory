export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-ap01-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" > "$RUN_DIR/evidence/tc-ap01-session.txt" 2>&1
SHA=$("$HARNESS/seed-silver.sh" auth 'LOCKED = True')
echo "$SHA" > "$RUN_DIR/evidence/tc-ap01-sha.txt"
celestia request > "$RUN_DIR/evidence/tc-ap01-grade.json" 2>&1 <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$SHA" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$SHA"}
JSON
grep -c 'question=true' "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-ap01-asked.txt"

export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
sed -i '' 's/^silver_approver = "user"/silver_approver = "factory"/' "$FACTORY_HOME/config/factory.toml"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- grep -q 'the settings need no approval' "$FACTORY_HOME/gate/state/.factory/escalations.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" "$RUN_DIR/evidence/tc-ap01-escalations.jsonl"
cat "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-ap01-inbox.jsonl"

export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
sed -i '' 's/^silver_approver = "factory"/silver_approver = "user"/' "$FACTORY_HOME/config/factory.toml"
SHA=$(cat "$RUN_DIR/evidence/tc-ap01-sha.txt"); SHORT=$(echo "$SHA" | cut -c1-12)
ask() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:$1:51:$SHORT$2", "action": "$1", "story_id": "5-8", "pr": 51, "sha": "$SHA"}
JSON
}
ask merge "" > "$RUN_DIR/evidence/tc-ap01-merge.json" 2>&1
ask grade ":ask:1" > "$RUN_DIR/evidence/tc-ap01-grade-2.json" 2>&1
grep -c '"escalation.opened"' "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" > "$RUN_DIR/evidence/tc-ap01-opened.txt"

"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"

