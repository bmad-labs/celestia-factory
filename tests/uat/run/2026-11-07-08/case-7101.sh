#!/bin/bash
# Generated from TC-7.1-01-a-move-writes-one-reading-for-the-stories-sessions.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-08
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

snap() {
  local tag="$1"
  local dir="$RUN_DIR/evidence/$tag"
  mkdir -p "$dir/meter" "$dir/runs" "$dir/agents" "$dir/registry"
  cp "$FACTORY/runs/7-1/cost.jsonl" "$dir/runs/cost.jsonl" 2>/dev/null
  cp "$FACTORY/runs/7-1/state.jsonl" "$dir/runs/state.jsonl" 2>/dev/null
  cp "$FACTORY/runs/7-1/grades.jsonl" "$dir/runs/grades.jsonl" 2>/dev/null
  cp "$FACTORY/budget.json" "$dir/budget.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/health.json" "$dir/registry/health.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/sessions.json" "$dir/registry/sessions.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/write-journal.txt" "$dir/registry/write-journal.txt" 2>/dev/null
  cp "$FACTORY_HOME"/meter/*.json "$dir/meter/" 2>/dev/null
  cp "$FACTORY/labs/lab-1/agents/lab-1-dev/sessions.jsonl" "$dir/agents/lab-1-dev.jsonl" 2>/dev/null
  cp "$FACTORY/labs/lab-1/agents/lab-1-validator/sessions.jsonl" "$dir/agents/lab-1-validator.jsonl" 2>/dev/null
  cp "$FACTORY/agents/review-lead/sessions.jsonl" "$dir/agents/review-lead.jsonl" 2>/dev/null
  cp "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" "$dir/plan.yaml" 2>/dev/null
  echo "snap $tag"
}

echo '===== block 1 (case line 32) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7101-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7101-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-7
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The daily loop and cost share one design.
    approved_by: 0199a6f0-0710-7000-8000-000000000710
stories:
  - id: 7-1
    unit: epic-7
    title: Cost of every finished Story
    kind: feature
    depends_on: []
    touches: ["runtime/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/prd.md
        anchor: story-7-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Story 7-1\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-7-1-cost.md"
cp "$SPECS/factory-plan.yaml" "$RUN_DIR/evidence/tc-7101-plan.yaml"
python3 - "$FACTORY" "$FACTORY_HOME/meter" <<'PY'
import json, pathlib, sys
factory, meter = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
meter.mkdir(parents=True, exist_ok=True)
sha = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e"
sessions = [
    ("lab-1-dev", "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "7-1", 3.41),
    ("lab-1-validator", "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d", None, 1.2),
    ("review-lead", "8b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e", None, 0.5),
]
for agent_id, session_id, story_id, cost in sessions:
    where = (
        factory / "labs/lab-1/agents" / agent_id / "sessions.jsonl"
        if agent_id != "review-lead"
        else factory / "agents/review-lead/sessions.jsonl"
    )
    where.parent.mkdir(parents=True, exist_ok=True)
    fields = {
        "id": f"0199a6f0-0710-7000-8000-{abs(hash(agent_id)) % 10**12:012d}",
        "time": "2026-11-07T09:00:00Z",
        "agent": "runner",
        "kind": "session.started",
        "request_id": f"runner:start:{session_id}",
        "agent_id": agent_id,
        "session_id": session_id,
        "resumed": False,
        "display_name": agent_id,
        "cwd": f"/tmp/cfuat-37/home/work/{agent_id}",
        "model": "claude-sonnet-5-5",
        "effort": "high",
        "autocompact_window": 500000,
        "runtime_sha": sha,
        "transcript": f"/tmp/cfuat-37/home/claude/projects/x/{session_id}.jsonl",
    }
    if story_id is not None:
        fields["story_id"] = story_id
    where.write_text(json.dumps(fields) + "\n", encoding="utf-8")
    reading = {"session_id": session_id, "cost_usd": cost, "written_at": "2026-11-07T09:01:00Z"}
    if agent_id == "lab-1-dev":
        reading["cache_write_tokens"] = 1200
        reading["recache_tokens_if_cold"] = 900
    (meter / f"{session_id}.json").write_text(json.dumps(reading) + "\n", encoding="utf-8")
PY
for path in labs/lab-1/agents/lab-1-dev/sessions.jsonl labs/lab-1/agents/lab-1-validator/sessions.jsonl \
  agents/review-lead/sessions.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The session logs and their journal lines are written before the runner restarts; `start-harness.sh`
# kills the old process and starts one that reads the journal from disk, so the seed is not a stray
# change the state commit may archive.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7101-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7101-harness-2.txt"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-7101-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7101-dm-session.txt"
echo "--- verify case line 120: Then** the runner answered and the deploy finished"
_out=$( grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7101-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 120 PASS expected=1"; else echo "VERIFY 120 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 120: Then** the runner answered and the deploy finished"
_out=$( grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7101-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 120 PASS expected=1"; else echo "VERIFY 120 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 121: And** the runner restarted over the seeded home with the ses"
_out=$( grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7101-harness-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "3" ]; then echo "VERIFY 121 PASS expected=3"; else echo "VERIFY 121 FAIL expected=3 observed=$_out rc=$_rc"; fi

echo "--- verify case line 122: And** the three session logs and three meter files exist"
_out=$( python3 -c 'import json,sys; print(sum(1 for p in sys.argv[1:] if __import__("pathlib").Path(p).exists()))' "$FACTORY/labs/lab-1/agents/lab-1-dev/sessions.jsonl" "$FACTORY/labs/lab-1/agents/lab-1-validator/sessions.jsonl" "$FACTORY/agents/review-lead/sessions.jsonl" "$FACTORY_HOME/meter/6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5.json" "$FACTORY_HOME/meter/7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d.json" "$FACTORY_HOME/meter/8b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "6" ]; then echo "VERIFY 122 PASS expected=6"; else echo "VERIFY 122 FAIL expected=6 observed=$_out rc=$_rc"; fi
snap tc-7101-after-1

echo '===== block 2 (case line 126) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:7-1:1", "story_id": "7-1", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-7101-claim.json" 2>&1
cat "$RUN_DIR/evidence/tc-7101-claim.json"
python3 - "$FACTORY/runs/7-1/cost.jsonl" > "$RUN_DIR/evidence/tc-7101-reading.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")] if __import__("os").path.exists(sys.argv[1]) else []
readings = [row for row in rows if row["kind"] == "cost.reading"]
print("records", len(readings))
if len(readings) == 1:
    row = readings[0]
    # The writer orders entries by session start, not by Agent; sort by Agent so the evidence line is stable.
    entries = sorted(row["readings"], key=lambda entry: entry["agent_id"])
    print("move", row["story_id"], row["state"], row["request_id"])
    print("agents", ",".join(entry["agent_id"] for entry in entries))
    print("costs", ",".join(f'{entry["agent_id"]}={entry["cost_usd"]}' for entry in entries))
    print("cache", ",".join(
        f'{entry["agent_id"]}={entry.get("cache_write_tokens") or 0}/{entry.get("recache_tokens_if_cold") or 0}'
        for entry in entries))
PY
cat "$RUN_DIR/evidence/tc-7101-reading.txt"
echo "--- verify case line 156: Then** the claim answered ok and moved the run to claimed"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7101-claim.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 156 PASS expected=1"; else echo "VERIFY 156 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 157: And** the Story's cost log holds one reading for that move"
_out=$( grep -c '^records 1$' "$RUN_DIR/evidence/tc-7101-reading.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 157 PASS expected=1"; else echo "VERIFY 157 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 158: And** it is keyed by the move's request id and names the new"
_out=$( grep -c '^move 7-1 claimed runner:cost:delivery-manager:claim:7-1:1$' "$RUN_DIR/evidence/tc-7101-reading.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 158 PASS expected=1"; else echo "VERIFY 158 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 159: And** it names the Dev Agent, the App Validator and the Revi"
_out=$( grep -c '^agents lab-1-dev,lab-1-validator,review-lead$' "$RUN_DIR/evidence/tc-7101-reading.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 159 PASS expected=1"; else echo "VERIFY 159 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 160: And** each session's cumulative cost is stored"
_out=$( grep -c '^costs lab-1-dev=3.41,lab-1-validator=1.2,review-lead=0.5$' "$RUN_DIR/evidence/tc-7101-reading.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 160 PASS expected=1"; else echo "VERIFY 160 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 161: And** the Dev Agent's entry keeps both cache counts and the "
_out=$( grep -c '^cache lab-1-dev=1200/900,lab-1-validator=0/0,review-lead=0/0$' "$RUN_DIR/evidence/tc-7101-reading.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 161 PASS expected=1"; else echo "VERIFY 161 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap tc-7101-after-2

echo '===== block 3 (case line 165) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY_HOME/meter/6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
reading = json.loads(path.read_text())
reading["cost_usd"] = 5.03
reading["written_at"] = "2026-11-07T09:09:00Z"
path.write_text(json.dumps(reading) + "\n")
PY
SESSION_PID=$$ python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-1 \
  > "$RUN_DIR/evidence/tc-7101-dev-session.txt" 2>&1
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "lab-1-dev:run:7-1:building:1", "story_id": "7-1", "to": "building"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-7101-building.json" 2>&1
cat "$RUN_DIR/evidence/tc-7101-building.json"
python3 - "$FACTORY/runs/7-1/cost.jsonl" > "$RUN_DIR/evidence/tc-7101-readings.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
readings = [row for row in rows if row["kind"] == "cost.reading"]
print("records", len(readings))
print("states", ",".join(row["state"] for row in readings))
last = readings[-1]
print("last", last["request_id"],
      next(entry["cost_usd"] for entry in last["readings"] if entry["agent_id"] == "lab-1-dev"))
PY
cat "$RUN_DIR/evidence/tc-7101-readings.txt"
echo "--- verify case line 199: Then** the Dev Agent's own move landed"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7101-building.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 199 PASS expected=1"; else echo "VERIFY 199 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 200: And** the cost log now holds two readings, in move order"
_out=$( grep -c '^records 2$' "$RUN_DIR/evidence/tc-7101-readings.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 200 PASS expected=1"; else echo "VERIFY 200 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 200: And** the cost log now holds two readings, in move order"
_out=$( grep -c '^states claimed,building$' "$RUN_DIR/evidence/tc-7101-readings.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 200 PASS expected=1"; else echo "VERIFY 200 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 201: And** the second reading is keyed by that move and stores th"
_out=$( grep -c '^last runner:cost:lab-1-dev:run:7-1:building:1 5.03$' "$RUN_DIR/evidence/tc-7101-readings.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 201 PASS expected=1"; else echo "VERIFY 201 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap tc-7101-after-3

echo '===== block 4 (case line 205) ====='
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
