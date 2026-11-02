#!/bin/sh
# TC-3.8-03, in the order the case gives it: the rate-limit reason, its Thens, then the default reason.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
CASE=/Users/admin/celestia-factory/tests/uat/testcases/TC-3.8-03-status-shows-the-pause-reason.md
cd "$RUN_DIR" || exit 1

echo "=== Given control.json holds paused: true and a reason the User did not take"
./extract-case.sh "$CASE" block 1 > /tmp/tc-3803-a.sh
sh /tmp/tc-3803-a.sh

echo "--- Then: the first line starts with Paused. and ends with the reason"
head -1 "$RUN_DIR/evidence/tc-3803-status.txt"
echo "--- And: the answer stays at three lines"
grep -c . "$RUN_DIR/evidence/tc-3803-status.txt"
echo "--- And: --json exits 0"
tail -1 "$RUN_DIR/evidence/tc-3803-status.json"
echo "--- And: --json carries the same summary with the reason"
python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline())["data"]; print(d["state"], "rate limit" in d["summary"])' "$RUN_DIR/evidence/tc-3803-status.json"
echo "--- And: the --json keys are the eight the contract names"
python3 -c 'import json,sys; print(sorted(json.loads(open(sys.argv[1]).readline())["data"]))' "$RUN_DIR/evidence/tc-3803-status.json"

echo "=== Given the same file holds the default reason 'User asked'"
./extract-case.sh "$CASE" block 2 > /tmp/tc-3803-b.sh
sh /tmp/tc-3803-b.sh

echo "--- Then: the state line is the plain Paused. sentence"
head -1 "$RUN_DIR/evidence/tc-3803-default-reason.txt"
echo "--- And: 'User asked' is not on it"
grep -c 'User asked' "$RUN_DIR/evidence/tc-3803-default-reason.txt" || true
