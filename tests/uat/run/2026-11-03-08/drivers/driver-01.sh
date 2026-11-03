#!/bin/sh
set -u
export RUN_DIR=/tmp/cfuat-run/2026-11-03-08
export PROJECT_ROOT=/Users/admin/celestia-factory
cd "$PROJECT_ROOT" || exit 1

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4101-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4101-harness.txt"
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
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4101-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4101-session.txt"

echo "=== CHECK 1 harness facts"
grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4101-harness.txt"
echo "=== CHECK 2 DM session registered"
grep -c 'registered delivery-manager delivery-manager Domain Keeper' "$RUN_DIR/evidence/tc-4101-session.txt"

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4101-create.json" 2> "$RUN_DIR/evidence/tc-4101-create.err"
{"request_id": "delivery-manager:request:lab-create:epic-1", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}
JSON
cat "$RUN_DIR/evidence/tc-4101-create.json"
grep -E '"request.submitted"|"request.done"|"request.refused"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4101-requests.jsonl"
grep '"lab.created"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4101-lab-created.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/general.jsonl" \
  "$RUN_DIR/evidence/tc-4101-channel.jsonl" 2>&1
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4101-sessions.json"
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl" \
  "$RUN_DIR/evidence/tc-4101-validator-sessions.jsonl" 2>&1
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4101-windows.txt" 2>&1
test -d "$FACTORY_HOME/gate/state/.factory/labs/lab-1"
echo "lab-folder-exit=$?" > "$RUN_DIR/evidence/tc-4101-folder.txt"
cp "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  "$RUN_DIR/evidence/tc-4101-dm-inbox.jsonl" 2>&1

echo "=== CHECK 3 answer state|outcome"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], "|", d["outcome"])' "$RUN_DIR/evidence/tc-4101-create.json"
echo "=== CHECK 4 lab.created fields"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["lab_id"], r["term_set"], r["lab_name"], r["dev_name"], r["validator_name"], r["port_base"])' "$RUN_DIR/evidence/tc-4101-lab-created.jsonl"
echo "=== CHECK 5 lab folder"
cat "$RUN_DIR/evidence/tc-4101-folder.txt"
echo "=== CHECK 6 request kinds and outside key"
python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("outside_key") for r in rs if r["kind"]=="request.done"])' "$RUN_DIR/evidence/tc-4101-requests.jsonl"
echo "=== CHECK 7 channel header"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["channel"], r["owner"], r["visibility"], r["members"])' "$RUN_DIR/evidence/tc-4101-channel.jsonl"
echo "=== CHECK 8 registry display name"
python3 -c 'import json,sys; s=[x for x in json.load(open(sys.argv[1]))["sessions"] if x["agent_id"]=="lab-1-validator"][0]; print(s["display_name"])' "$RUN_DIR/evidence/tc-4101-sessions.json"
echo "=== CHECK 9 validator session.started"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["kind"], r["display_name"], r["cwd"])' "$RUN_DIR/evidence/tc-4101-validator-sessions.jsonl"
echo "=== CHECK 10 Ganyu window"
grep -c '^Ganyu$' "$RUN_DIR/evidence/tc-4101-windows.txt"
echo "=== CHECK 11 DM inbox item"
grep -c '"item":"request-outcome"' "$RUN_DIR/evidence/tc-4101-dm-inbox.jsonl"

echo "=== CLEANUP"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
