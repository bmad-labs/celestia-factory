export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY/agents/delivery-manager/inbox.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0478-7000-8000-000000000478", "time": "2026-11-04T08:35:00.000Z",
       "agent": "runner", "kind": "inbox.item", "request_id": "runner:build-result:uat-4709b",
       "to": "delivery-manager", "item": "build-result", "ref": "0199a6f0-0479-7000-8000-000000000479",
       "summary": "Story 4-7 build result: blocked; the spec stayed in-progress"}
open(sys.argv[1], "a", encoding="utf-8").write(json.dumps(row) + "\n")
PY
echo "Drive the Delivery Manager's session by hand again: 'celestia inbox', then its skill's step."
read -r -p "Press Enter when the second Delivery Manager turn has ended. " _
cp "$FACTORY/channels/dm-delivery-manager-lab-2-validator.jsonl" \
  "$RUN_DIR/evidence/tc-4709-lab-2-messages-after-blocked.jsonl" 2>/dev/null || true
cat "$RUN_DIR/evidence/tc-4709-lab-2-messages-after-blocked.jsonl" 2>/dev/null || echo "no message record"
