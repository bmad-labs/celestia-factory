#!/bin/sh
# TC-3.8-02, in the order the case gives it: first Given/When, its Thens, then the second Given/When
# and its Then. The case's cleanups run last when every Then passes.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
export FACTORY_HOME=/tmp/cfuat-38/home
CASE=/Users/admin/celestia-factory/tests/uat/testcases/TC-3.8-02-socket-addressed-message-recorded.md
cd "$RUN_DIR" || exit 1

echo "=== Given a registered caller and a live review-lead; When a delivered message to its socket pid"
./extract-case.sh "$CASE" block 1 > /tmp/tc-3802-a.sh
sh /tmp/tc-3802-a.sh

echo "--- Then: the hook exits 0 and answers nothing"
cat "$RUN_DIR/evidence/tc-3802-hook.exit"
test -s "$RUN_DIR/evidence/tc-3802-hook.json"
echo "stdout_empty=$?"
test -s "$RUN_DIR/evidence/tc-3802-hook.err"
echo "stderr_empty=$?"
echo "--- And: one channel.message sits in the channel file"
wc -l < "$RUN_DIR/evidence/tc-3802-dm.jsonl"
echo "--- And: from, to, via and the text"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["from"], r["to"], r["via"], r["text"])' "$RUN_DIR/evidence/tc-3802-dm.jsonl"
echo "--- And: no dm-recipient problem was opened"
test ! -e "$FACTORY_HOME/registry/health.json"
echo "health_absent=$?"

echo "=== Given an address whose pid names no session; When the hook reports to 99999"
./extract-case.sh "$CASE" block 2 > /tmp/tc-3802-b.sh
sh /tmp/tc-3802-b.sh

echo "--- Then: nothing is recorded"
wc -l < "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl"
echo "--- And: one dm-recipient problem names the address and the pid reason"
python3 -c 'import json,sys; p=json.load(open(sys.argv[1]))["problems"][0]; print(p["key"], "uds:/tmp/cc-socks/99999.sock" in p["message"], "pid" in p["message"])' "$FACTORY_HOME/registry/health.json"
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["problems"][0]["message"])' "$FACTORY_HOME/registry/health.json"
