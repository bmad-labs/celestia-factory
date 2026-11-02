#!/bin/sh
# TC-3.8-05: run the case's own block, print its Thens, then the second Given the case gives as prose
# ("a page inside the bound ... Then the whole text comes back with message Done").
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
export FACTORY_HOME=/tmp/cfuat-38/home
CASE=/Users/admin/celestia-factory/tests/uat/testcases/TC-3.8-05-records-show-stops-at-the-bound.md
cd "$RUN_DIR" || exit 1

echo "--- precondition: no page is larger than the bound yet"
test ! -e "$FACTORY_HOME/gate/state/.factory/wiki/uat-big.md"
echo "page_absent=$?"

echo "=== Given a Wiki page of 90,000 characters; When the Agent runs celestia records show"
./extract-case.sh "$CASE" block 1 > /tmp/tc-3805-a.sh
sh /tmp/tc-3805-a.sh

echo "--- Then: the command exits 0"
tail -1 "$RUN_DIR/evidence/tc-3805-show.json"
echo "--- And: text holds exactly the bound, 75,000 characters"
python3 -c 'import json,sys; print(len(json.loads(open(sys.argv[1]).readline())["data"]["text"]))' "$RUN_DIR/evidence/tc-3805-show.json"
echo "--- And: message names the 25,000-token cap and the cut"
python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["message"])' "$RUN_DIR/evidence/tc-3805-show.json"

echo "=== Given a page inside the bound; When the Agent shows it"
printf 'short page\n' > "$FACTORY_HOME/gate/state/.factory/wiki/uat-small.md"
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  SESSION_PID=$$ "$FACTORY_HOME/bin/celestia" records show --path wiki/uat-small.md \
    > "$RUN_DIR/evidence/tc-3805-small.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-3805-small.json"
'
echo "--- Then: the whole text comes back and message is Done"
tail -1 "$RUN_DIR/evidence/tc-3805-small.json"
python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline()); print(repr(d["data"]["text"]), repr(d["message"]))' "$RUN_DIR/evidence/tc-3805-small.json"
