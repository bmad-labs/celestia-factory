#!/bin/zsh
# One look at the court: Agent statuses, open PRs and issues, the newest records, unread inbox items, and
# `celestia` calls older than STUCK_CALL_S.
#
# Usage: court_snapshot.sh [number of records, default 12]
# Env:   FACTORY_HOME and FACTORY_REPO (required), CLAUDE_BIN, STUCK_CALL_S (default 120).
# Run it in the guest login shell: zsh -lic 'tests/uat/harness/court_snapshot.sh 15'

set -u
: "${FACTORY_HOME:?FACTORY_HOME is not set}" "${FACTORY_REPO:?FACTORY_REPO is not set}"
N=${1:-12}
CLAUDE_BIN=${CLAUDE_BIN:-$HOME/.celestia/tools/claude/2.1.308/claude}
STUCK_CALL_S=${STUCK_CALL_S:-120}
RECORDS=$FACTORY_HOME/gate/state/.factory

echo "== $(date -u +%H:%M:%S) UTC"
echo "-- Agents"
CLAUDE_CONFIG_DIR=$FACTORY_HOME/claude "$CLAUDE_BIN" agents --json 2>/dev/null \
  | python3 -I -c 'import json,sys; [print("  ", a["name"], a["status"], a["pid"]) for a in json.load(sys.stdin)]'
echo "-- open PRs"
gh pr list -R "$FACTORY_REPO" --state open --json number,headRefName,baseRefName,title \
  --jq '.[] | "   #\(.number) \(.headRefName) -> \(.baseRefName)  \(.title[:70])"'
echo "-- open issues"
gh issue list -R "$FACTORY_REPO" --state open --json number,title --jq '.[] | "   #\(.number) \(.title[:90])"'
python3 -I - "$RECORDS" "$N" <<'PY'
import glob, json, sys
records_dir, count = sys.argv[1], int(sys.argv[2])
records = []
for path in glob.glob(records_dir + "/**/*.jsonl", recursive=True):
    if "/archive/" in path:
        continue
    for line in open(path):
        if line.strip():
            record = json.loads(line)
            record["_path"] = path
            records.append(record)
records.sort(key=lambda record: record.get("time", ""))
print("-- newest records")
for record in records[-count:]:
    what = record.get("item") or record.get("to") or record.get("status") or record.get("action") or ""
    text = str(record.get("summary") or record.get("text") or "")[:90].replace("\n", " ")
    print("  ", record.get("time", "")[11:19], record.get("agent"), record.get("kind"), what, "|", text)
print("-- unread inbox items")
for path in glob.glob(records_dir + "/agents/*/inbox.jsonl") + glob.glob(records_dir + "/labs/*/agents/*/inbox.jsonl"):
    log = [json.loads(line) for line in open(path) if line.strip()]
    acked = {item for record in log if record["kind"] == "inbox.acked" for item in record.get("items", [])}
    for record in log:
        if record["kind"] == "inbox.item" and record["id"] not in acked:
            print("  ", path.split("/")[-2], record["time"][11:19], record.get("item"), str(record.get("summary", ""))[:80])
PY
echo "-- celestia calls older than ${STUCK_CALL_S} s"
ps -axo pid=,etime=,command= | awk -v limit="$STUCK_CALL_S" '/cli_app\.py/ && !/awk/ {
  n = split($2, t, "[-:]"); s = 0; for (i = 1; i <= n; i++) s = s * 60 + t[i]
  if (s > limit) print "  ", $1, $2, substr($0, index($0, "cli_app.py") + 11, 90) }'
