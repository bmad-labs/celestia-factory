export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4703-pane.txt")
DEV_PANE_ID=$(sed -n 's/^dev_pane=\([^ ]*\) dev_pid=.*/\1/p' "$RUN_DIR/evidence/tc-4703-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
cat > "$RUN_DIR/tc-4703-validating.json" <<'JSON'
{"request_id": "lab-1-validator:run:4-7:validating:3f9a1c2b7d4e", "story_id": "4-7",
 "to": "validating", "lab_id": "lab-1", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
cat > "$RUN_DIR/tc-4703-dev.json" <<'JSON'
{"request_id": "lab-1-dev:run:4-7:validating:3f9a1c2b7d4e", "story_id": "4-7",
 "to": "validating", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
cat > "$RUN_DIR/tc-4703.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" run set < "$RUN_DIR/tc-4703-validating.json" > "$RUN_DIR/evidence/tc-4703-validating.json" 2>&1
echo "validating_exit=\$?" > "$RUN_DIR/evidence/tc-4703-validating.exit"
SH
cat > "$RUN_DIR/tc-4703-dev.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" run set < "$RUN_DIR/tc-4703-dev.json" > "$RUN_DIR/evidence/tc-4703-dev.json" 2>&1
echo "dev_exit=\$?" > "$RUN_DIR/evidence/tc-4703-dev.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4703.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4703-validating.exit" && break
  sleep 1
done
tmux -L celestia send-keys -t "$DEV_PANE_ID" "sh $RUN_DIR/tc-4703-dev.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4703-dev.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4703-validating.exit" "$RUN_DIR/evidence/tc-4703-validating.json" \
    "$RUN_DIR/evidence/tc-4703-dev.exit" "$RUN_DIR/evidence/tc-4703-dev.json"
cp "$STATE" "$RUN_DIR/evidence/tc-4703-state.jsonl"
