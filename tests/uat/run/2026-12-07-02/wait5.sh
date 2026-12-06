#!/bin/sh
# Wait for todo-cli.5 to enter the plan as a live run, or for 12 minutes.
F=/Users/admin/.celestia/bmad-labs-celestia-factory-test/gate/state/.factory
T0=$(date +%s)
while :; do
  if [ -s "$F/runs/todo-cli.5/state.jsonl" ]; then
    printf '%s todo-cli.5 run state: %s\n' "$(date -u +%FT%TZ)" "$(tail -1 "$F/runs/todo-cli.5/state.jsonl")"
    exit 0
  fi
  if [ $(( $(date +%s) - T0 )) -gt 720 ]; then
    printf '%s todo-cli.5 never left the plan; runs: %s\n' "$(date -u +%FT%TZ)" "$(ls "$F/runs")"
    exit 1
  fi
  sleep 15
done
