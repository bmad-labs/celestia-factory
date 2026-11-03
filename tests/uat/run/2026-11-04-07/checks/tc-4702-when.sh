#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W1 cat "$RUN_DIR/evidence/tc-4702-staging.exit"
check W2 python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if l.strip()][0]; print(r["target"], "story_id" in r, r["result"])' "$RUN_DIR/evidence/tc-4702-grades.jsonl"
check W3 python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"])' "$RUN_DIR/evidence/tc-4702-no-story.json"
check W4 python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"], d["message"].startswith("scenario_id"))' "$RUN_DIR/evidence/tc-4702-bad-scenario.json"
check W5 cat "$RUN_DIR/evidence/tc-4702-dev.exit"
check W6 python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"])' "$RUN_DIR/evidence/tc-4702-dev.json"
check W7 python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows), sorted({r["scenario_id"] for r in rows}))' "$RUN_DIR/evidence/tc-4702-grades.jsonl"
