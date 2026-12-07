#!/bin/zsh
source /tmp/case-env.sh
echo "== court state before cleanup $(date -u +%Y-%m-%dT%H:%M:%SZ) =="
cd "$PRODUCT_ROOT"
"$CELESTIA" status 2>&1
for name in "$(jq -r '.. | objects | select(.agent_id? == "po") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)" \
            "$(jq -r '.. | objects | select(.agent_id? == "architect") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)" \
            "$(jq -r '.. | objects | select(.agent_id? == "delivery-manager") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)" \
            "$(jq -r '.. | objects | select(.agent_id? == "review-lead") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)" \
            "$(jq -r '.. | objects | select(.agent_id? == "operations-director") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"; do
  say "$name" "UAT 9.19 is over; go back to your normal work."
done
sleep 30
echo "== stop $(date -u +%Y-%m-%dT%H:%M:%SZ) =="
"$CELESTIA" stop 2>&1 | tail -3
echo "== status after $(date -u +%Y-%m-%dT%H:%M:%SZ) =="
"$CELESTIA" status 2>&1
