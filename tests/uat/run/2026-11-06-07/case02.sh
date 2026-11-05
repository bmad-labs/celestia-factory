#!/bin/bash
# TC-6.5-02, bash blocks in order, verbatim from the test case.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6507/tc-6502
mkdir -p "$RUN_DIR"

# --- Given: a fresh harness home, an approved three-Story unit, and an idle PO session
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6502-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6502-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
python3 - "$SPECS/factory-plan.yaml" <<'PY'
import sys
ref = """      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-{n}
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
"""
stories = "".join(
    f"""  - id: 6-{n}
    unit: epic-6
    title: Story 6-{n}
    kind: feature
    depends_on: []
    touches: ["src/part{n}/**"]
    blueprint_refs:
{ref.format(n=n)}"""
    for n in (1, 2, 3)
)
text = f"""version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature spans three Stories.
    approved_by: 0199a6f0-0652-7000-8000-000000000652
stories:
{stories}"""
open(sys.argv[1], "w", encoding="utf-8").write(text)
PY
printf -- '---\ntitle: Story 6-1\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-1-one.md"
printf -- '---\ntitle: Story 6-2\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-2-two.md"
printf -- '---\ntitle: Story 6-3\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-3-three.md"
cp "$SPECS/factory-plan.yaml" "$RUN_DIR/evidence/tc-6502-plan.yaml"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" po po "Nahida" \
  > "$RUN_DIR/evidence/tc-6502-po-session.txt" 2>&1
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6502-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6502-po-session.txt"

# --- When: the Delivery Manager claims the first Story of that unit
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:6-1:1", "story_id": "6-1", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6502-claim.json" 2>&1
cat "$RUN_DIR/evidence/tc-6502-claim.json"
cp "$FACTORY/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-6502-po-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-6502-po-bell.txt" 2>/dev/null || true
tail -n 1 "$FACTORY/runs/6-1/state.jsonl" > "$RUN_DIR/evidence/tc-6502-claim-record.json"
python3 - "$RUN_DIR/evidence/tc-6502-po-inbox.jsonl" "$RUN_DIR/evidence/tc-6502-claim-record.json" \
  "$RUN_DIR/evidence/tc-6502-po-bell.txt" > "$RUN_DIR/evidence/tc-6502-facts.txt" <<'PY'
import json, sys
try:
    rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
except OSError:
    rows = []
record = json.load(open(sys.argv[2], encoding="utf-8"))
try:
    bell = open(sys.argv[3], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len([row for row in rows if row["kind"] == "inbox.item"]))
print("move", record["from"], record["to"], record["lab_id"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6502-facts.txt"

# --- When: the Delivery Manager claims the unit's last Story in a second home
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
"$HARNESS/stop-harness.sh" > "$RUN_DIR/evidence/tc-6502-stop.txt" 2>&1
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6502-harness-again.txt" 2>&1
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
    reason: One Feature spans two Stories.
    approved_by: 0199a6f0-0652-7000-8000-000000000652
stories:
  - id: 6-1
    unit: epic-6
    title: Story 6-1
    kind: feature
    depends_on: []
    touches: ["src/part1/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 6-2
    unit: epic-6
    title: Story 6-2
    kind: feature
    depends_on: ["6-1"]
    touches: ["src/part2/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Story 6-1\nstatus: done\n---\n' > "$SPECS/spec-6-1-one.md"
printf -- '---\ntitle: Story 6-2\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-6-2-two.md"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" po po "Nahida" \
  > "$RUN_DIR/evidence/tc-6502-po-session-again.txt" 2>&1
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6502-dm-session-again.txt" 2>&1
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:6-2:1", "story_id": "6-2", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6502-claim-last.json" 2>&1
cat "$RUN_DIR/evidence/tc-6502-claim-last.json"
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print("items", len([r for r in rows if r["kind"] == "inbox.item"]))' \
  "$FACTORY/agents/po/inbox.jsonl" > "$RUN_DIR/evidence/tc-6502-facts-last.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6502-facts-last.txt"
