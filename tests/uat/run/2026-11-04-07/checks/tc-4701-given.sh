#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check C1 grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4701-harness.txt"
check C2 python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print([s["agent_id"] for s in rows])' "$FACTORY_HOME/registry/sessions.json"
check C3 python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["to"], r["lab_id"])' "$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"
check C4 bash -c 'test ! -e "$FACTORY_HOME/gate/state/.factory/runs/4-7/holdouts.jsonl"; echo $?'
