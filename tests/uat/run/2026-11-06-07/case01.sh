#!/bin/bash
# TC-6.5-01, bash blocks in order, verbatim from the test case.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6507/tc-6501
mkdir -p "$RUN_DIR"

# --- Given: a fresh harness home, an approved two-Story unit, and an idle PO session
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6501-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6501-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature spans both Stories.
    approved_by: 0199a6f0-0650-7000-8000-000000000650
stories:
  - id: 6-1
    unit: epic-6
    title: Release report when a Feature is done
    kind: feature
    depends_on: []
    touches: ["src/release/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 6-2
    unit: epic-6
    title: Problems the User files become Stories
    kind: feature
    depends_on: ["6-1"]
    touches: ["src/observe/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Release report when a Feature is done\nstatus: done\n---\n' > "$SPECS/spec-6-1-release.md"
printf -- '---\ntitle: Problems the User files become Stories\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-2-issues.md"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" po po "Nahida" \
  > "$RUN_DIR/evidence/tc-6501-po-session.txt" 2>&1
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6501-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6501-po-session.txt"

# --- When: the Delivery Manager claims the unit's last Story
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:6-2:1", "story_id": "6-2", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6501-claim.json" 2>&1
cat "$RUN_DIR/evidence/tc-6501-claim.json"
cp "$FACTORY/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-6501-po-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-6501-po-bell.txt" 2>/dev/null || true
tail -n 1 "$FACTORY/runs/6-2/state.jsonl" > "$RUN_DIR/evidence/tc-6501-claim-record.json"
python3 - "$RUN_DIR/evidence/tc-6501-po-inbox.jsonl" "$RUN_DIR/evidence/tc-6501-claim-record.json" \
  "$RUN_DIR/evidence/tc-6501-po-bell.txt" > "$RUN_DIR/evidence/tc-6501-facts.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
items = [row for row in rows if row["kind"] == "inbox.item"]
record = json.load(open(sys.argv[2], encoding="utf-8"))
try:
    bell = open(sys.argv[3], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len(items))
for item in items:
    print("item", item["to"], item["item"])
    print("id", item["request_id"])
    print("move", record["from"], record["to"], record["lab_id"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6501-facts.txt"

# --- When: the PO reads the item's summary
export RUN_DIR
python3 - "$RUN_DIR/evidence/tc-6501-po-inbox.jsonl" > "$RUN_DIR/evidence/tc-6501-summary.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
item = [row for row in rows if row["kind"] == "inbox.item"][0]
print("summary", item["summary"])
print("ref", item["ref"])
PY
cat "$RUN_DIR/evidence/tc-6501-summary.txt"
