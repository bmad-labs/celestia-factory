#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check C1 grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4703-harness.txt"
check C2 grep -c '^  - id: 4-7$' "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
check C3 python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(rows[-1]["to"])' "$STATE"
check C4 python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print(sorted(s["agent_id"] for s in rows))' "$FACTORY_HOME/registry/sessions.json"
