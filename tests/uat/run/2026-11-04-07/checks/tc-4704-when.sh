#!/bin/bash
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/tmp/cfuat-run/2026-11-04-07
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/node/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT"
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"

check() { printf '%s|' "$1"; shift; "$@" 2>&1; }

check W1 bash -c 'test "$(cat "$RUN_DIR/evidence/tc-4704-app-head.txt")" = "$(sed -n "s/^sha=//p" "$RUN_DIR/evidence/tc-4704-sha.txt")"; echo $?'
check W2 cat "$RUN_DIR/evidence/tc-4704-dirty.exit"
check W3 cat "$RUN_DIR/evidence/tc-4704-app-env.txt"
check W4 git -C "$FACTORY_HOME/work/lab-1/validator/.app" show "$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4704-sha.txt"):.factory-runtime/config/factory.toml"
