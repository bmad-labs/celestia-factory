#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W1 cat "$RUN_DIR/evidence/tc-4707-fail.exit"
check W2 python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-4707-fail.json"
check W3 cat "$RUN_DIR/evidence/tc-4707-runs.exit"
check W4 cat "$RUN_DIR/evidence/tc-4707-app.exit"
check W5 cat "$RUN_DIR/evidence/tc-4707-docker.txt"
check W6 cat "$RUN_DIR/evidence/tc-4707-compose-ps.txt"
check W7 cat "$RUN_DIR/evidence/tc-4707-log.exit"
check W8 git -C "$FACTORY_HOME/work/lab-1/validator" worktree list
