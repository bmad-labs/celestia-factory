#!/bin/sh
set -u
export RUN_DIR=/tmp/cfuat-run/2026-11-03-08
export PROJECT_ROOT=/Users/admin/celestia-factory
cd "$PROJECT_ROOT" || exit 1

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4103-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4103-harness.txt"
. "$HARNESS/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory/labs.jsonl" <<'PY'
import json, sys, uuid
with open(sys.argv[1], "w", encoding="utf-8") as log:
    log.write(json.dumps({
        "id": str(uuid.uuid4()),
        "time": "2026-11-03T09:00:00.000Z",
        "agent": "runner",
        "kind": "lab.created",
        "request_id": "runner:lab-create:lab-1",
        "lab_id": "lab-1",
        "work_unit": "epic-1",
        "term_set": "teyvat",
        "lab_name": "Liyue",
        "dev_name": "Keqing",
        "validator_name": "Ganyu",
        "port_base": 4100,
    }) + "\n")
print("seeded Lab 1")
PY
cp "$FACTORY_HOME/gate/state/.factory/labs.jsonl" "$RUN_DIR/evidence/tc-4103-seeded-labs.jsonl"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null

echo "=== CHECK 1 socket"
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4103-harness.txt"
echo "=== CHECK 2 seeded names"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["lab_name"], r["dev_name"], r["validator_name"])' "$RUN_DIR/evidence/tc-4103-seeded-labs.jsonl"

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4103-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:lab-2", "action": "lab-create", "lab_id": "lab-2", "work_unit": "epic-1", "names": {"lab": "liyue", "dev": "Kokomi", "validator": "Gorou"}}
JSON
cat "$RUN_DIR/evidence/tc-4103-create.json"
grep -E '"request.submitted"|"request.refused"|"request.done"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4103-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4103-requests.jsonl"
grep -c '"lab_id": "lab-2"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4103-lab-2-lines.txt"
cat "$RUN_DIR/evidence/tc-4103-lab-2-lines.txt"
test -e "$FACTORY_HOME/gate/state/.factory/labs/lab-2"
echo "lab-2-folder-exit=$?" > "$RUN_DIR/evidence/tc-4103-folder.txt"
cat "$RUN_DIR/evidence/tc-4103-folder.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4103-windows.txt" 2>&1
grep -c '^Kokomi$' "$RUN_DIR/evidence/tc-4103-windows.txt" \
  > "$RUN_DIR/evidence/tc-4103-kokomi-windows.txt"
cat "$RUN_DIR/evidence/tc-4103-kokomi-windows.txt"

echo "=== CHECK 3 answer state code"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4103-create.json"
echo "=== CHECK 4 request kinds and refusal codes"
python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("code") for r in rs if r["kind"]=="request.refused"])' "$RUN_DIR/evidence/tc-4103-requests.jsonl"
echo "=== CHECK 5 no lab-2 line"
cat "$RUN_DIR/evidence/tc-4103-lab-2-lines.txt"
echo "=== CHECK 6 no lab-2 folder"
cat "$RUN_DIR/evidence/tc-4103-folder.txt"
echo "=== CHECK 7 no Kokomi tab"
cat "$RUN_DIR/evidence/tc-4103-kokomi-windows.txt"

echo "=== CLEANUP"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
