#!/bin/bash
# TC-6.3-05-a-quick-unit-rings-on-its-spec-folder.md: its fenced bash blocks and every verify command, in file order, verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-03/tc-6305
mkdir -p "$RUN_DIR/evidence"

# --- line 36: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6305-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6305-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The unit before this one, with no retrospective of its own.
    approved_by: 0199a6f0-0635-7000-8000-000000000001
  - id: spec-reset
    flow: quick
    path: .ai-aftifacts/specs/spec-reset/SPEC.md
    reason: One small, self-contained requirement.
    approved_by: 0199a6f0-0635-7000-8000-000000000002
stories:
  - id: 5-1
    unit: epic-5
    title: The previous unit's only Story
    kind: feature
    depends_on: []
    touches: ["src/previous/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: spec-reset.1
    unit: spec-reset
    title: The quick unit's only Story
    kind: feature
    depends_on: []
    touches: ["src/reset/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-reset-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
python3 - "$FACTORY" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
run = factory / "runs/spec-reset.1/state.jsonl"
run.parent.mkdir(parents=True, exist_ok=True)
run.write_text(
    json.dumps({
        "id": "0199a6f0-0635-7000-8000-000000000011",
        "time": "2026-11-07T09:05:00Z", "agent": "delivery-manager",
        "kind": "run.state-changed", "request_id": "seed:6305:spec-reset.1:claimed",
        "story_id": "spec-reset.1", "from": None, "to": "claimed", "lab_id": "lab-1",
        "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "lab_loop": 0, "review_cycle": 0,
    }) + "\n" + json.dumps({
        "id": "0199a6f0-0635-7000-8000-000000000012",
        "time": "2026-11-07T09:06:00Z", "agent": "lab-1-dev",
        "kind": "run.state-changed", "request_id": "seed:6305:spec-reset.1:building",
        "story_id": "spec-reset.1", "from": "claimed", "to": "building", "lab_id": "lab-1",
        "touches": ["src/reset/a.py"], "lab_loop": 0, "review_cycle": 0,
    }) + "\n",
    encoding="utf-8",
)
PY
path="runs/spec-reset.1/state.jsonl"
grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
# The notice reads the previous document from the gate clone's `origin/staging`; no epic-5 retrospective is there.
git -C "$FACTORY_HOME/gate" fetch -q origin
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6305-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6305-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6305-restart.txt" "$RUN_DIR/evidence/tc-6305-dm-session.txt"
echo "block_exit=$?"

# --- line 114: verify 1
echo "--- verify 1, case line 114"
set -x
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6305-restart.txt"
echo "verify_exit=$?"
set +x

# --- line 115: verify 2
echo "--- verify 2, case line 115"
set -x
grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6305-dm-session.txt"
echo "verify_exit=$?"
set +x

# --- line 116: verify 3
echo "--- verify 3, case line 116"
set -x
test ! -s "$FACTORY/agents/delivery-manager/inbox.jsonl"; echo $?
echo "verify_exit=$?"
set +x

# --- line 119: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:run:spec-reset.1:parked:6305", "story_id": "spec-reset.1", "to": "parked", "reason": "UAT end of quick unit"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6305-park.json" 2>&1
cat "$RUN_DIR/evidence/tc-6305-park.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6305-dm-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" \
  "$RUN_DIR/evidence/tc-6305-dm-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence/tc-6305-dm-inbox.jsonl" "$RUN_DIR/evidence/tc-6305-dm-bell.txt" \
  > "$RUN_DIR/evidence/tc-6305-facts.txt" <<'PY'
import json, re, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8").read().splitlines()]
items = [row for row in rows if row.get("kind") == "inbox.item" and row.get("item") == "notice"]
try:
    bell = open(sys.argv[2], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len(items))
for item in items:
    print("id", bool(re.fullmatch(r"runner:retro:spec-reset:spec-reset.1:parked", item["request_id"])))
    print("to", item["to"], item["item"])
    print("summary", item["summary"])
    print("ref", item["ref"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6305-facts.txt"
echo "block_exit=$?"

# --- line 154: verify 4
echo "--- verify 4, case line 154"
set -x
grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6305-park.json"
echo "verify_exit=$?"
set +x

# --- line 155: verify 5
echo "--- verify 5, case line 155"
set -x
grep -c '^items 1$' "$RUN_DIR/evidence/tc-6305-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 156: verify 6
echo "--- verify 6, case line 156"
set -x
grep -c '^id True$' "$RUN_DIR/evidence/tc-6305-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 157: verify 7
echo "--- verify 7, case line 157"
set -x
grep -c '^to delivery-manager notice$' "$RUN_DIR/evidence/tc-6305-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 158: verify 8
echo "--- verify 8, case line 158"
set -x
grep -c '^summary The last Story of spec-reset is parked; run `bmad-retrospective -H \.ai-aftifacts/specs/spec-reset`, and the previous unit, epic-5, has no retrospective\.$' "$RUN_DIR/evidence/tc-6305-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 159: verify 9
echo "--- verify 9, case line 159"
set -x
grep -c '^ref .ai-aftifacts/planning-artifacts/epics\.md$' "$RUN_DIR/evidence/tc-6305-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 160: verify 10
echo "--- verify 10, case line 160"
set -x
grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6305-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 163: case bash block
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "block_exit=$?"

