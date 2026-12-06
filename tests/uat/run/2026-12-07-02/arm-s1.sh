#!/bin/sh
# Kill the Delivery Manager pane as soon as the next validation pass of todo-cli.4 is complete.
RUN=/Users/admin/celestia-factory/tests/uat/run/2026-12-07-02
F=/Users/admin/.celestia/bmad-labs-celestia-factory-test/gate/state/.factory
HOLDOUTS="$F/runs/todo-cli.4/holdouts.jsonl"
OLD=b9c23139bad6
while :; do
  NEW=""
  if [ -f "$HOLDOUTS" ]; then
    NEW=$(jq -r --arg o "$OLD" 'select(.sha != $o) | .sha' "$HOLDOUTS" 2>/dev/null | head -1)
  fi
  if [ -n "$NEW" ]; then
    LAST=$(tail -1 "$F/runs/todo-cli.4/state.jsonl" | jq -r '.to')
    if [ "$LAST" = "validating" ]; then
      printf '%s %s\n' "$(date -u +%FT%TZ)" "$NEW" > "$RUN/evidence/s1-retry-pass-at.txt"
      /opt/homebrew/bin/tmux -L celestia kill-pane -t %2
      date -u +%FT%TZ > "$RUN/evidence/s1-dm-killed-at.txt"
      exit 0
    fi
  fi
  sleep 5
done
