#!/bin/bash
# Out-of-band observer for TC-6.4-04 (not part of the case): snapshots registry/epic-restart.json,
# registry/stop.json and runs/6-2/state.jsonl into this run's evidence folder each time one changes.
# The case's own verify lines are untouched; this only makes the hold-time and post-park values readable.
set -u
GUEST=admin@192.168.64.50
SSH=(ssh -i "$HOME/.ssh/factory_lab" -o IdentitiesOnly=yes -o UserKnownHostsFile="$HOME/.tart-box/known_hosts" "$GUEST")
EV=/Users/tannt/Work/GIT/Personal/Sources/celestia-factory/tests/uat/run/2026-11-07-06/tc-6404/evidence
HOME_DIR=/tmp/cfuat-37/home
mkdir -p "$EV"
prev_ask=-; prev_stop=-; prev_state=-; n=0
for _ in $(seq 1 240); do
  ask=$("${SSH[@]}" "cat $HOME_DIR/registry/epic-restart.json 2>/dev/null" | shasum | awk '{print $1}')
  stop=$("${SSH[@]}" "cat $HOME_DIR/registry/stop.json 2>/dev/null" | shasum | awk '{print $1}')
  state=$("${SSH[@]}" "cat $HOME_DIR/gate/state/.factory/runs/6-2/state.jsonl 2>/dev/null" | shasum | awk '{print $1}')
  stamp=$(date -u +%Y%m%dT%H%M%SZ)
  if [ "$ask" != "$prev_ask" ]; then
    "${SSH[@]}" "cat $HOME_DIR/registry/epic-restart.json 2>/dev/null" > "$EV/tc-6404-ask-$stamp.json"
    prev_ask=$ask
  fi
  if [ "$stop" != "$prev_stop" ]; then
    "${SSH[@]}" "cat $HOME_DIR/registry/stop.json 2>/dev/null" > "$EV/tc-6404-stop-$stamp.json"
    prev_stop=$stop
    n=$((n+1))
  fi
  if [ "$state" != "$prev_state" ]; then
    "${SSH[@]}" "cat $HOME_DIR/gate/state/.factory/runs/6-2/state.jsonl 2>/dev/null" > "$EV/tc-6404-state-$stamp.jsonl"
    prev_state=$state
  fi
  if [ "$n" -ge 1 ]; then break; fi
  sleep 5
done
echo "watch done snapshots=$n"
