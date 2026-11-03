#!/bin/sh
set -u
export RUN_DIR=/tmp/cfuat-run/2026-11-03-08
export PROJECT_ROOT=/Users/admin/celestia-factory
cd "$PROJECT_ROOT" || exit 1

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4104-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4104-harness.txt"
. "$HARNESS/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory" <<'PY'
import json, sys, uuid
from pathlib import Path
factory = Path(sys.argv[1])
(factory / "runs/1-2").mkdir(parents=True, exist_ok=True)
(factory / "labs.jsonl").write_text(json.dumps({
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
}) + "\n", encoding="utf-8")
(factory / "runs/1-2/state.jsonl").write_text(json.dumps({
    "id": str(uuid.uuid4()),
    "time": "2026-11-03T09:05:00.000Z",
    "agent": "delivery-manager",
    "kind": "run.state-changed",
    "request_id": "delivery-manager:run:1-2:claimed",
    "story_id": "1-2",
    "from": None,
    "to": "claimed",
    "lab_id": "lab-1",
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f90a1b2c",
}) + "\n", encoding="utf-8")
print("seeded Lab 1 and Story 1-2 claimed in it")
PY
sleep 900 >/dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-4104-validator-pid.txt"
SESSION_PID=$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt") \
  python3 "$HARNESS/write-session.py" lab-1-validator validator Ganyu \
  > "$RUN_DIR/evidence/tc-4104-validator-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4104-validator-session.txt"
cp "$FACTORY_HOME/gate/state/.factory/runs/1-2/state.jsonl" "$RUN_DIR/evidence/tc-4104-run-state.jsonl"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null

echo "=== CHECK 1 socket"
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4104-harness.txt"
echo "=== CHECK 2 deployed"
grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4104-harness.txt"
echo "=== CHECK 3 story state"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readlines()[-1]); print(r["to"], r["lab_id"])' "$RUN_DIR/evidence/tc-4104-run-state.jsonl"
echo "=== CHECK 4 validator pid alive"
kill -0 "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")"; echo $?
echo "=== CHECK 5 validator registered"
grep -c 'registered lab-1-validator validator Ganyu' "$RUN_DIR/evidence/tc-4104-validator-session.txt"

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4104-destroy.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4104-destroy.json"
grep -E '"request.submitted"|"request.refused"|"request.done"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4104-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4104-requests.jsonl"
grep -c '"lab.destroyed"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4104-destroyed-lines.txt"
cat "$RUN_DIR/evidence/tc-4104-destroyed-lines.txt"
test -e "$FACTORY_HOME/registry/stop.json"
echo "stop-file-exit=$?" > "$RUN_DIR/evidence/tc-4104-stop-file.txt"
cat "$RUN_DIR/evidence/tc-4104-stop-file.txt"
kill -0 "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")"
echo "validator-alive-exit=$?" > "$RUN_DIR/evidence/tc-4104-validator-alive.txt"
cat "$RUN_DIR/evidence/tc-4104-validator-alive.txt"
python3 - "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4104-registry.txt" <<'PY'
import json, sys
sessions = json.load(open(sys.argv[1], encoding="utf-8"))["sessions"]
print([s["agent_id"] for s in sessions if s["agent_id"] == "lab-1-validator"])
PY
cat "$RUN_DIR/evidence/tc-4104-registry.txt"

echo "=== CHECK 6 answer state code"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4104-destroy.json"
echo "=== CHECK 7 request kinds and refusal codes"
python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("code") for r in rs if r["kind"]=="request.refused"])' "$RUN_DIR/evidence/tc-4104-requests.jsonl"
echo "=== CHECK 8 no lab.destroyed"
cat "$RUN_DIR/evidence/tc-4104-destroyed-lines.txt"
echo "=== CHECK 9 no stop order"
cat "$RUN_DIR/evidence/tc-4104-stop-file.txt"
echo "=== CHECK 10 validator alive"
cat "$RUN_DIR/evidence/tc-4104-validator-alive.txt"
echo "=== CHECK 11 validator still registered"
cat "$RUN_DIR/evidence/tc-4104-registry.txt"

HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
mkdir -p "$FACTORY/archive/runs/1-2/state"
mv "$FACTORY/runs/1-2/state.jsonl" "$FACTORY/archive/runs/1-2/state/20261101T090000000000Z.jsonl"
test -e "$FACTORY/runs/1-2/state.jsonl"
echo "live-state-exit=$?" > "$RUN_DIR/evidence/tc-4104-live-state.txt"
cat "$RUN_DIR/evidence/tc-4104-live-state.txt"
find "$FACTORY/archive/runs/1-2/state" -type f > "$RUN_DIR/evidence/tc-4104-archive.txt"
cat "$RUN_DIR/evidence/tc-4104-archive.txt"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4104-destroy-archived.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1:archived", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4104-destroy-archived.json"
grep -c '"lab.destroyed"' "$FACTORY/labs.jsonl" > "$RUN_DIR/evidence/tc-4104-destroyed-after.txt"
cat "$RUN_DIR/evidence/tc-4104-destroyed-after.txt"
test -e "$FACTORY_HOME/registry/stop.json"
echo "stop-file-exit=$?" > "$RUN_DIR/evidence/tc-4104-stop-after.txt"
cat "$RUN_DIR/evidence/tc-4104-stop-after.txt"
kill -0 "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")"
echo "validator-alive-exit=$?" > "$RUN_DIR/evidence/tc-4104-alive-after.txt"
cat "$RUN_DIR/evidence/tc-4104-alive-after.txt"

echo "=== CHECK 12 live state gone"
cat "$RUN_DIR/evidence/tc-4104-live-state.txt"
echo "=== CHECK 13 archive copy"
grep -c 'archive/runs/1-2/state/' "$RUN_DIR/evidence/tc-4104-archive.txt"
echo "=== CHECK 14 archived answer state code"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4104-destroy-archived.json"
echo "=== CHECK 15 no lab.destroyed after"
cat "$RUN_DIR/evidence/tc-4104-destroyed-after.txt"
echo "=== CHECK 16 no stop order after"
cat "$RUN_DIR/evidence/tc-4104-stop-after.txt"
echo "=== CHECK 17 validator alive after"
cat "$RUN_DIR/evidence/tc-4104-alive-after.txt"

echo "=== CLEANUP"
kill "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
