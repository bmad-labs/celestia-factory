export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4706-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4706-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
export FACTORY_LAB_PORT_BASE=4100 FACTORY_LAB_DB=lab-1 FACTORY_LAB_PROJECT=lab-1
cd "$VALIDATOR"
git worktree add --quiet --detach .app "$SHA"
cd .app
mkdir -p "../.runs/$SHA12"
sh start.sh > "../app-start-$SHA12.log" 2>&1
echo "first_exit=$?" >> "$RUN_DIR/evidence/tc-4706-attempts.txt"
sh start.sh >> "../app-start-$SHA12.log" 2>&1
echo "second_exit=$?" >> "$RUN_DIR/evidence/tc-4706-attempts.txt"
cat > "$RUN_DIR/tc-4706-help.json" <<JSON
{"request_id": "lab-1-validator:help:4-7:lab:1", "story_id": "4-7",
 "blocked": "The app did not start twice; see $VALIDATOR/app-start-$SHA12.log",
 "tried": "Started the app from a clean checkout of $SHA, then retried once.",
 "looked": ["The start log: the start command exited 1 twice.", "The product's own README: it names no setup step."],
 "options": ["Fix the start command.", "Start it by hand."],
 "recommendation": "Fix the start command."}
JSON
cat > "$RUN_DIR/tc-4706.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" help-request open < "$RUN_DIR/tc-4706-help.json" > "$RUN_DIR/evidence/tc-4706-help.json" 2>&1
echo "help_exit=\$?" > "$RUN_DIR/evidence/tc-4706-help.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4706.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4706-help.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4706-attempts.txt" "$RUN_DIR/evidence/tc-4706-help.exit" \
    "$RUN_DIR/evidence/tc-4706-help.json"
cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-4706-help-records.jsonl"
cp "$VALIDATOR/app-start-$SHA12.log" "$RUN_DIR/evidence/tc-4706-start.log"
