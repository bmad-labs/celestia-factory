#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W1 python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); print(a["status"], b["status"], a["data"]["record_id"]==b["data"]["record_id"])' "$RUN_DIR/evidence/tc-4701-first.json" "$RUN_DIR/evidence/tc-4701-again.json"
check W2 cat "$RUN_DIR/evidence/tc-4701-first.exit" "$RUN_DIR/evidence/tc-4701-again.exit"
check W3 python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=rows[0]; print(len(rows), r["kind"], r["agent"], sorted(k for k in r if k not in ("id","time","agent","kind","request_id")))' "$RUN_DIR/evidence/tc-4701-records.jsonl"
check W4 grep -c 'the login locks' "$RUN_DIR/evidence/tc-4701-records.jsonl"
