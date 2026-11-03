#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W1 cat "$RUN_DIR/evidence/tc-4703-validating.exit"
check W2 python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=rows[-1]; print(len(rows), r["agent"], r["from"], r["to"], r["lab_id"], r["sha"])' "$RUN_DIR/evidence/tc-4703-state.jsonl"
check W3 cat "$RUN_DIR/evidence/tc-4703-dev.exit"
check W4 python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"])' "$RUN_DIR/evidence/tc-4703-dev.json"
check W5 python3 -c 'import json,sys; print(len([1 for l in open(sys.argv[1]) if l.strip()]))' "$RUN_DIR/evidence/tc-4703-state.jsonl"
