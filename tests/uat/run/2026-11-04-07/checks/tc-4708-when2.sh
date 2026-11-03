#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W3 cat "$RUN_DIR/evidence/tc-4708-load2.json"
check W4 cat "$RUN_DIR/evidence/tc-4708-mode.txt"
check W5 cat "$RUN_DIR/evidence/tc-4708-app-env.txt"
check W6 bash -c '( set -a; . "$FACTORY_HOME/secrets/app.env"; set +a; printf "%s\n" "$UAT_APP_SECRET" )'
