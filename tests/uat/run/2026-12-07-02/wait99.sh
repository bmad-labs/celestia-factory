#!/bin/sh
# Wait until PR 99 is closed, or 15 minutes pass. Print the state either way.
cd /Users/admin/uat/celestia-factory-test || exit 2
T0=$(date +%s)
while :; do
  state=$(gh pr view 99 --repo bmad-labs/celestia-factory-test --json state --jq .state 2>/dev/null)
  now=$(date +%s)
  if [ "$state" = "CLOSED" ] || [ "$state" = "MERGED" ]; then
    printf '%s PR99 %s after %s s\n' "$(date -u +%FT%TZ)" "$state" "$((now - T0))"
    exit 0
  fi
  if [ $((now - T0)) -gt 900 ]; then
    printf '%s PR99 still %s after %s s\n' "$(date -u +%FT%TZ)" "$state" "$((now - T0))"
    exit 1
  fi
  sleep 20
done
