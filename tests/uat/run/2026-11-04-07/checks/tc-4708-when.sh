#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W1 python3 -c 'import sys; code, _, message = open(sys.argv[1]).read().strip().partition("|"); print(code, "UAT_APP_SECRET" in message)' "$RUN_DIR/evidence/tc-4708-load.json"
check W2 cat "$RUN_DIR/evidence/tc-4708-env.exit"
