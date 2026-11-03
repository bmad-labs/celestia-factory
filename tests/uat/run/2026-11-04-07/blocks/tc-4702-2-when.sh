export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4702-pane.txt")
DEV_PANE_ID=$(sed -n 's/^dev_pane=\([^ ]*\) dev_pid=.*/\1/p' "$RUN_DIR/evidence/tc-4702-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
cat > "$RUN_DIR/tc-4702-staging.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:staging:HS-07:3f9a1c2b7d4e", "target": "staging",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fail"}
JSON
cat > "$RUN_DIR/tc-4702-no-story.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-08:3f9a1c2b7d4e", "target": "story",
 "scenario_id": "HS-08", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4702-bad-scenario.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-09:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "holdouts/HS-09.md", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4702-dev.json" <<'JSON'
{"request_id": "lab-1-dev:holdout:4-7:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4702.sh" <<SH
CLI="$CLI"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4702-staging.json" > "$RUN_DIR/evidence/tc-4702-staging.json" 2>&1
echo "staging_exit=\$?" > "$RUN_DIR/evidence/tc-4702-staging.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4702-no-story.json" > "$RUN_DIR/evidence/tc-4702-no-story.json" 2>&1
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4702-bad-scenario.json" > "$RUN_DIR/evidence/tc-4702-bad-scenario.json" 2>&1
echo "done" > "$RUN_DIR/evidence/tc-4702-validator.done"
SH
cat > "$RUN_DIR/tc-4702-dev.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" holdout result < "$RUN_DIR/tc-4702-dev.json" > "$RUN_DIR/evidence/tc-4702-dev.json" 2>&1
echo "dev_exit=\$?" > "$RUN_DIR/evidence/tc-4702-dev.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4702.sh" Enter
tmux -L celestia send-keys -t "$DEV_PANE_ID" "sh $RUN_DIR/tc-4702-dev.sh" Enter
for _ in $(seq 1 40); do
  test -f "$RUN_DIR/evidence/tc-4702-validator.done" && test -f "$RUN_DIR/evidence/tc-4702-dev.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4702-staging.exit" "$RUN_DIR/evidence/tc-4702-staging.json" \
    "$RUN_DIR/evidence/tc-4702-no-story.json" "$RUN_DIR/evidence/tc-4702-bad-scenario.json" \
    "$RUN_DIR/evidence/tc-4702-dev.exit" "$RUN_DIR/evidence/tc-4702-dev.json"
cp "$FACTORY_HOME/gate/state/.factory/grades/staging-holdouts.jsonl" "$RUN_DIR/evidence/tc-4702-grades.jsonl"
