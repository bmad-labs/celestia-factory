#!/bin/bash
# Out-of-band observer for the TC-6.4-04 re-run (not part of the case): snapshots
# registry/epic-restart.json, registry/stop.json and runs/6-2/state.jsonl whenever one changes.
set -u
GUEST=admin@192.168.64.50
SSH=(ssh -i "$HOME/.ssh/factory_lab" -o IdentitiesOnly=yes -o UserKnownHostsFile="$HOME/.tart-box/known_hosts" "$GUEST")
EV=/Users/tannt/Work/GIT/Personal/Sources/celestia-factory/tests/uat/run/2026-11-07-06/tc-6404b/evidence
FACTORY=/tmp/cfuat-37/home/gate/state/.factory
mkdir -p "$EV"
prev_ask=-; prev_stop=-; prev_state=-
for i in $(seq 1 200); do
  stamp=$(date -u +%Y%m%dT%H%M%SZ)-$i
  ask=$("${SSH[@]}" "cat /tmp/cfuat-37/home/registry/epic-restart.json 2>/dev/null" | shasum | awk '{print $1}')
  if [ "$ask" != "$prev_ask" ]; then
    body=$("${SSH[@]}" "cat /tmp/cfuat-37/home/registry/epic-restart.json 2>/dev/null")
    if [ -n "$body" ]; then printf '%s\n' "$body" > "$EV/tc-6404b-ask-$stamp.json"; fi
    prev_ask=$ask
  fi
  stop=$("${SSH[@]}" "cat /tmp/cfuat-37/home/registry/stop.json 2>/dev/null" | shasum | awk '{print $1}')
  if [ "$stop" != "$prev_stop" ]; then
    body=$("${SSH[@]}" "cat /tmp/cfuat-37/home/registry/stop.json 2>/dev/null")
    if [ -n "$body" ]; then printf '%s\n' "$body" > "$EV/tc-6404b-stop-$stamp.json"; fi
    prev_stop=$stop
  fi
  state=$("${SSH[@]}" "cat $FACTORY/runs/6-2/state.jsonl 2>/dev/null" | shasum | awk '{print $1}')
  if [ "$state" != "$prev_state" ]; then
    body=$("${SSH[@]}" "cat $FACTORY/runs/6-2/state.jsonl 2>/dev/null")
    if [ -n "$body" ]; then printf '%s\n' "$body" > "$EV/tc-6404b-state-$stamp.jsonl"; fi
    prev_state=$state
  fi
  if ls "$EV"/tc-6404b-stop-*.json >/dev/null 2>&1; then break; fi
  sleep 3
done
echo "watch2 done"
