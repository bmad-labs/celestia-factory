#!/bin/sh
set -u
export RUN_DIR=/tmp/cfuat-run/2026-11-03-08
export PROJECT_ROOT=/Users/admin/celestia-factory
cd "$PROJECT_ROOT" || exit 1

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4105-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4105-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
  agents) exec python3 "{harness}/claude-stand-in.py" "$@" ;;
esac
exec sleep 3600
''')
path.chmod(0o755)
print("stand-in written:", path)
PY
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4105-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:epic-1", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}
JSON
cat "$RUN_DIR/evidence/tc-4105-create.json"
python3 - "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4105-validator-pid.txt" <<'PY'
import json, sys
sessions = json.load(open(sys.argv[1], encoding="utf-8"))["sessions"]
print(next(s["pid"] for s in sessions if s["agent_id"] == "lab-1-validator"))
PY
cat "$RUN_DIR/evidence/tc-4105-validator-pid.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4105-windows-before.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4105-windows-before.txt"

echo "=== CHECK 1 create answer"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["outcome"])' "$RUN_DIR/evidence/tc-4105-create.json"
echo "=== CHECK 2 Ganyu tab"
grep -c '^Ganyu$' "$RUN_DIR/evidence/tc-4105-windows-before.txt"
echo "=== CHECK 3 validator pid alive"
kill -0 "$(cat "$RUN_DIR/evidence/tc-4105-validator-pid.txt")"; echo $?

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4105-destroy.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4105-destroy.json"
grep -E '"lab.created"|"lab.destroyed"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4105-labs.jsonl"
cat "$RUN_DIR/evidence/tc-4105-labs.jsonl"
test -d "$FACTORY_HOME/gate/state/.factory/labs/lab-1"
echo "lab-folder-exit=$?" > "$RUN_DIR/evidence/tc-4105-folder.txt"
cat "$RUN_DIR/evidence/tc-4105-folder.txt"
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-4105-stop-notice.json" 2>&1
cat "$RUN_DIR/evidence/tc-4105-stop-notice.json"
# The NOTICE step waits for a final save or the real 180 s timeout, then a 10 s grace: 240 s is the budget.
for _ in $(seq 1 48); do
  grep -q '"end_reason":"lab-destroyed"' \
    "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl" 2>/dev/null &&
    test ! -e "$FACTORY_HOME/registry/stop.json" && break
  sleep 5
done
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl" \
  "$RUN_DIR/evidence/tc-4105-validator-sessions.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-4105-validator-sessions.jsonl"
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4105-sessions-after.json"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4105-windows-after.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4105-windows-after.txt"
test -e "$FACTORY_HOME/registry/stop.json"
echo "stop-file-after-exit=$?" > "$RUN_DIR/evidence/tc-4105-stop-after.txt"
cat "$RUN_DIR/evidence/tc-4105-stop-after.txt"
cp "$FACTORY_HOME/gate/state/.factory/requests.jsonl" "$RUN_DIR/evidence/tc-4105-requests.jsonl"

echo "=== CHECK 4 destroy answer"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], "|", d["outcome"])' "$RUN_DIR/evidence/tc-4105-destroy.json"
echo "=== CHECK 5 labs kinds and work_unit"
python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("work_unit") for r in rs if r["kind"]=="lab.destroyed"])' "$RUN_DIR/evidence/tc-4105-labs.jsonl"
echo "=== CHECK 6 lab folder kept"
cat "$RUN_DIR/evidence/tc-4105-folder.txt"
echo "=== CHECK 7 stop notice mode and end reasons"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["mode"], [s["end_reason"] for s in d["sessions"]])' "$RUN_DIR/evidence/tc-4105-stop-notice.json"
echo "=== CHECK 8 session.ended"
python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if "session.ended" in l][0]; print(r["agent_id"], r["end_reason"], r["final_save"])' "$RUN_DIR/evidence/tc-4105-validator-sessions.jsonl"
echo "=== CHECK 9 registry entry gone"
grep -c 'lab-1-validator' "$RUN_DIR/evidence/tc-4105-sessions-after.json"
echo "=== CHECK 10 Ganyu tab gone"
grep -c '^Ganyu$' "$RUN_DIR/evidence/tc-4105-windows-after.txt"
echo "=== CHECK 11 stop record deleted"
cat "$RUN_DIR/evidence/tc-4105-stop-after.txt"
echo "=== CHECK 12 request.done outside key"
grep -c '"outside_key":"lab-destroy:lab-1"' "$RUN_DIR/evidence/tc-4105-requests.jsonl"

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4105-replay.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:lab-1:again", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Inazuma", "dev": "Ayaka", "validator": "Sara"}}
JSON
cat "$RUN_DIR/evidence/tc-4105-replay.json"
grep -c '"lab.created"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4105-created-after.txt"
cat "$RUN_DIR/evidence/tc-4105-created-after.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4105-windows-replay.txt" 2>&1
grep -c '^Sara$' "$RUN_DIR/evidence/tc-4105-windows-replay.txt" \
  > "$RUN_DIR/evidence/tc-4105-sara-windows.txt"
cat "$RUN_DIR/evidence/tc-4105-sara-windows.txt"

echo "=== CHECK 13 replay answer"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4105-replay.json"
echo "=== CHECK 14 no second lab.created"
cat "$RUN_DIR/evidence/tc-4105-created-after.txt"
echo "=== CHECK 15 no Sara tab"
cat "$RUN_DIR/evidence/tc-4105-sara-windows.txt"

echo "=== CLEANUP"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
