export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
REF=$(python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["ref"])' "$FACTORY/agents/delivery-manager/inbox.jsonl")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=delivery-manager FACTORY_AGENT_ID=delivery-manager \
  "$CLI" records show --record run-state --id "$REF" > "$RUN_DIR/evidence/tc-4709-build-result.json"
cat "$RUN_DIR/evidence/tc-4709-build-result.json"
echo "Drive the Delivery Manager's session by hand: run 'celestia inbox', read the '## Validate a Story'"
echo "section of skills/factory-delivery-manager/SKILL.md, read the result by its ref, and let the"
echo "session add the contact and send the one SendMessage."
read -r -p "Press Enter when the Delivery Manager turn has ended. " _
cp "$FACTORY/contacts.json" "$RUN_DIR/evidence/tc-4709-contacts.json" 2>/dev/null || true
cp "$FACTORY/channels/dm-delivery-manager-lab-1-validator.jsonl" \
  "$RUN_DIR/evidence/tc-4709-lab-1-messages.jsonl" 2>/dev/null || true
cp "$FACTORY/channels/dm-delivery-manager-lab-2-validator.jsonl" \
  "$RUN_DIR/evidence/tc-4709-lab-2-messages.jsonl" 2>/dev/null || true
cat "$RUN_DIR/evidence/tc-4709-contacts.json" "$RUN_DIR/evidence/tc-4709-lab-2-messages.jsonl" 2>/dev/null \
  || echo "no contact or message record"
