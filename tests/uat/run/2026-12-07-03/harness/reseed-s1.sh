#!/bin/zsh
set -e
source /tmp/case-env.sh
cd "$PRODUCT_ROOT"
echo "== stop $(date -u +%Y-%m-%dT%H:%M:%SZ) =="
"$CELESTIA" stop 2>&1 | tail -3
echo "== start $(date -u +%Y-%m-%dT%H:%M:%SZ) =="
"$CELESTIA" start .ai-aftifacts/planning-artifacts 2>&1 | tail -2
for i in $(seq 1 60); do
  n=$("$CELESTIA" status --json 2>/dev/null | jq -r '[.data.agents[]|select(.status=="idle")]|length' 2>/dev/null)
  if [ "$n" = "5" ]; then
    echo "idle at $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    break
  fi
  sleep 10
done
STATE="$FACTORY/agents/delivery-manager"
mkdir -p "$STATE"
NOW="$(date -u +%Y-%m-%dT%H:%M:%S.000Z)"
printf '%s\n' "{\"id\":\"0199a6f0-0701-7000-8000-000000000902\",\"time\":\"$NOW\",\"agent\":\"lab-1-validator\",\"kind\":\"inbox.item\",\"request_id\":\"uat:9-19:s1:seeded2\",\"to\":\"delivery-manager\",\"item\":\"message\",\"ref\":\"0199a6f0-0100-7000-8000-000000000100\",\"summary\":\"todo-cli.4 passed validation at d049ace9; the Review Lead has no request yet.\"}" >> "$STATE/inbox.jsonl"
echo "seeded at $NOW"
tail -2 "$STATE/inbox.jsonl"
