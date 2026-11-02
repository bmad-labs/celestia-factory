#!/bin/sh
# TC-3.8-04: run the case's own block, then print what each Then asks for.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
export FACTORY_HOME=/tmp/cfuat-38/home
CASE=/Users/admin/celestia-factory/tests/uat/testcases/TC-3.8-04-unserved-command-answers-cf611.md
cd "$RUN_DIR" || exit 1

echo "--- precondition: celestia request --help"
"$FACTORY_HOME/bin/celestia" request --help > /dev/null
echo "help_exit=$?"

echo "=== Given a shell bound as the Delivery Manager; When it runs celestia request --action sync-staging"
./extract-case.sh "$CASE" block 1 > /tmp/tc-3804-a.sh
sh /tmp/tc-3804-a.sh

echo "--- Then: the command exits 1"
tail -1 "$RUN_DIR/evidence/tc-3804-request.json"
echo "--- And: the code is CF611"
head -1 "$RUN_DIR/evidence/tc-3804-request.json" | python3 -c 'import json,sys; print(json.load(sys.stdin)["code"])'
echo "--- And: the message names the command"
head -1 "$RUN_DIR/evidence/tc-3804-request.json" | grep -c 'agent.request'
echo "--- And: the answer is not CF999"
grep -c 'CF999' "$RUN_DIR/evidence/tc-3804-request.json" || true
echo "--- the whole answer"
head -1 "$RUN_DIR/evidence/tc-3804-request.json"
