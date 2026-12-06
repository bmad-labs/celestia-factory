#!/bin/zsh
# TC-9.20-01 scenario 4, as written in the case (seeded path: Story 9.19 not built).
export PROJECT_ROOT=/Users/admin/celestia-factory
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-12-07-02
export PRODUCT_REPO=bmad-labs/celestia-factory-test
export STORY=todo-cli.4
export STORY2=todo-cli.5
export STORY3=todo-cli.6
export GUI_UID=501
export CELESTIA=$FACTORY_HOME/bin/celestia
export FACTORY=$FACTORY_HOME/gate/state/.factory
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk -v n="$1" 'index($0, n) {print $1; exit}'; }
dm_name() { jq -r '.sessions[]? // .[]? | select(.agent_id=="delivery-manager") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }

SID="$(jq -r '.sessions[]? // .[]? | select(.agent_id=="delivery-manager") | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
DM_NAME="$(dm_name)"
date -u +%FT%TZ > "$RUN_DIR/evidence/s4-at.txt"
# Seeded path (pre-9.19) starts here: kill the pane so no outcome can race.
tmux -L celestia kill-pane -t "$(pane_of "$DM_NAME")"
date -u +%FT%TZ > "$RUN_DIR/evidence/s4-dm-killed-at.txt"
# One fresh item for both paths, with its own deadline in the future.
python3 -I - "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s4-item.txt" <<'PY'
import json, sys, uuid
from datetime import UTC, datetime
now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
item = str(uuid.uuid4())
record = {
    "id": item, "time": now, "agent": "runner", "kind": "inbox.item",
    "request_id": "uat:9-20:s4:item:" + item,
    "to": "delivery-manager", "item": "message", "ref": "uat:9-20-s4",
    "summary": "TC-9.20-01 scenario 4: decide the next step",
}
with open(sys.argv[1], "a", encoding="utf-8") as handle:
    handle.write(json.dumps(record) + "\n")
print(item, now)
PY
read -r ITEM ITEM_TIME < "$RUN_DIR/evidence/s4-item.txt"
ITEM_KEY="item:$ITEM"
ACKED="$(jq -r --arg i "$ITEM" 'select(.kind=="inbox.acked" and ((.items // []) | index($i))) | .id' "$FACTORY/agents/delivery-manager/inbox.jsonl" | wc -l | tr -d ' ')"
OVERDUE="$(jq -r --arg k "$ITEM_KEY" 'select(.obligation==$k)' "$FACTORY/obligations.jsonl" 2>/dev/null | wc -l | tr -d ' ')"
jq -c "select(.id==\"$ITEM\")" "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s4-item-record.jsonl"
printf 'acked=%s overdue=%s item_time=%s\n' "$ACKED" "$OVERDUE" "$ITEM_TIME" > "$RUN_DIR/evidence/s4-item-before.txt"
python3 -I - "$ITEM_TIME" <<'PY'
import sys
from datetime import UTC, datetime, timedelta
item_time = datetime.fromisoformat(sys.argv[1].replace("Z", "+00:00"))
assert datetime.now(UTC) < item_time + timedelta(minutes=2), "the item deadline already passed"
PY
# Seeded path: the one turn.ended. The live path blocks the DM and deletes this block.
python3 -I - "$FACTORY/agents/delivery-manager/turns.jsonl" "$SID" "$ITEM_TIME" > "$RUN_DIR/evidence/s4-unsettled-at.txt" <<'PY'
import json, sys, uuid
from datetime import datetime, timedelta
path, session_id, item_time = sys.argv[1], sys.argv[2], sys.argv[3]
turned = datetime.fromisoformat(item_time.replace("Z", "+00:00")) + timedelta(seconds=1)
stamp = turned.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
record = {
    "id": str(uuid.uuid4()), "time": stamp, "agent": "runner", "kind": "turn.ended",
    "request_id": "uat:9-20:s4:turn:" + session_id[:8],
    "agent_id": "delivery-manager", "session_id": session_id,
    "next": "unsettled", "reason": "TC-9.20-01 scenario 4", "blocks": 8,
}
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(record) + "\n")
print(stamp)
PY
TURN_TIME="$(cat "$RUN_DIR/evidence/s4-unsettled-at.txt")"
TURN_SECOND="${TURN_TIME%.*}Z"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- \
  sh -c "jq -e --arg k 'item:$ITEM' 'select(.action==\"rering\" and .obligation==\$k)' '$FACTORY/obligations.jsonl' >/dev/null"
jq -c --arg k "$ITEM_KEY" 'select(.obligation==$k)' "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s4-obligations.jsonl"
printf '%s %s %s\n' "$ITEM" "$ITEM_TIME" "$TURN_SECOND"
