export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4701-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
cat > "$RUN_DIR/tc-4701.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4701.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4701.json" > "$RUN_DIR/evidence/tc-4701-first.json" 2> "$RUN_DIR/evidence/tc-4701-first.err"
echo "first_exit=\$?" > "$RUN_DIR/evidence/tc-4701-first.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4701.json" > "$RUN_DIR/evidence/tc-4701-again.json" 2> "$RUN_DIR/evidence/tc-4701-again.err"
echo "again_exit=\$?" > "$RUN_DIR/evidence/tc-4701-again.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4701.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4701-again.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4701-first.exit" "$RUN_DIR/evidence/tc-4701-first.json" \
    "$RUN_DIR/evidence/tc-4701-again.exit" "$RUN_DIR/evidence/tc-4701-again.json"
cp "$FACTORY_HOME/gate/state/.factory/runs/4-7/holdouts.jsonl" "$RUN_DIR/evidence/tc-4701-records.jsonl"
