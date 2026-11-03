#!/bin/sh
set -u
export RUN_DIR=/tmp/cfuat-run/2026-11-03-08
export PROJECT_ROOT=/Users/admin/celestia-factory
cd "$PROJECT_ROOT" || exit 1

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4102-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4102-harness.txt"
. "$HARNESS/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory/labs.jsonl" <<'PY'
import json, sys, uuid
seeded = [
    ("lab-1", "Liyue", "Keqing", "Ganyu"),
    ("lab-2", "Inazuma", "Ayaka", "Sara"),
    ("lab-3", "Sumeru", "Tighnari", "Collei"),
    ("lab-4", "Fontaine", "Neuvillette", "Furina"),
    ("lab-5", "Natlan", "Mavuika", "Citlali"),
]
with open(sys.argv[1], "w", encoding="utf-8") as log:
    for lab_id, lab, dev, validator in seeded:
        number = int(lab_id.removeprefix("lab-"))
        log.write(json.dumps({
            "id": str(uuid.uuid4()),
            "time": "2026-11-03T09:00:00.000Z",
            "agent": "runner",
            "kind": "lab.created",
            "request_id": f"runner:lab-create:{lab_id}",
            "lab_id": lab_id,
            "work_unit": "epic-1",
            "term_set": "teyvat",
            "lab_name": lab,
            "dev_name": dev,
            "validator_name": validator,
            "port_base": 4000 + 100 * number,
        }) + "\n")
print("seeded", len(seeded), "labs")
PY
cp "$FACTORY_HOME/gate/state/.factory/labs.jsonl" "$RUN_DIR/evidence/tc-4102-seeded-labs.jsonl"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
grep -c '"lab.created"' "$RUN_DIR/evidence/tc-4102-seeded-labs.jsonl"

echo "=== CHECK 1 socket"
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4102-harness.txt"
echo "=== CHECK 2 deployed"
grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4102-harness.txt"

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4102-windows-before.txt" 2>&1
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4102-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:lab-6", "action": "lab-create", "lab_id": "lab-6", "work_unit": "epic-1", "names": {"lab": "Snezhnaya", "dev": "Tartaglia", "validator": "Arlecchino"}}
JSON
cat "$RUN_DIR/evidence/tc-4102-create.json"
grep -E '"request.submitted"|"request.refused"|"request.done"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4102-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4102-requests.jsonl"
grep -c '"lab_id": "lab-6"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4102-lab-6-lines.txt"
cat "$RUN_DIR/evidence/tc-4102-lab-6-lines.txt"
test -e "$FACTORY_HOME/gate/state/.factory/labs/lab-6"
echo "lab-6-folder-exit=$?" > "$RUN_DIR/evidence/tc-4102-folder.txt"
cat "$RUN_DIR/evidence/tc-4102-folder.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4102-windows-after.txt" 2>&1
diff "$RUN_DIR/evidence/tc-4102-windows-before.txt" "$RUN_DIR/evidence/tc-4102-windows-after.txt" \
  > "$RUN_DIR/evidence/tc-4102-windows-diff.txt"
echo "windows-diff-exit=$?" >> "$RUN_DIR/evidence/tc-4102-windows-diff.txt"
cat "$RUN_DIR/evidence/tc-4102-windows-diff.txt"

echo "=== CHECK 3 answer state code"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4102-create.json"
echo "=== CHECK 4 request kinds and refusal codes"
python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("code") for r in rs if r["kind"]=="request.refused"])' "$RUN_DIR/evidence/tc-4102-requests.jsonl"
echo "=== CHECK 5 no lab-6 line"
cat "$RUN_DIR/evidence/tc-4102-lab-6-lines.txt"
echo "=== CHECK 6 no lab-6 folder"
cat "$RUN_DIR/evidence/tc-4102-folder.txt"
echo "=== CHECK 7 no new window"
grep -c 'windows-diff-exit=0' "$RUN_DIR/evidence/tc-4102-windows-diff.txt"

echo "=== CLEANUP"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
