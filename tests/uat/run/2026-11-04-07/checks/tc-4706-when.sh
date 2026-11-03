#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W1 cat "$RUN_DIR/evidence/tc-4706-attempts.txt"
check W2 grep -c 'start attempt failed' "$RUN_DIR/evidence/tc-4706-start.log"
check W3 python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=[x for x in rows if x["kind"]=="help.opened"][-1]; print(r["step"], r["story_id"])' "$RUN_DIR/evidence/tc-4706-help-records.jsonl"
check W4 python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=[x for x in rows if x["kind"]=="help.opened"][-1]; print("app-start-" in r["blocked"] and r["blocked"].endswith(".log"))' "$RUN_DIR/evidence/tc-4706-help-records.jsonl"
