#!/bin/bash
# Generated from TC-7.1-02-the-merge-writes-one-summary-after-a-drop.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-09/diag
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

echo '===== block 1 (case line 33) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7102-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-7102
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/7-1-story-cost origin/staging
RECORDS="$SCRATCH/.ai-aftifacts/implementation-artifacts"
mkdir -p "$RECORDS" "$SCRATCH/runtime"
cat > "$RECORDS/spec-7-1-cost.md" <<'MD'
---
title: '7.1 Cost of every finished Story'
status: 'in-review'
---

## Tasks & Acceptance
MD
cat > "$RECORDS/sprint-status.yaml" <<'YAML'
last_updated: 11-07-2026 09:00
development_status:
  epic-7: in-progress
  7-1-cost-of-every-finished-story: in-review
  7-2-the-librarian: backlog
YAML
printf 'COST = True\n' > "$SCRATCH/runtime/cost.py"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "7-1: the cost proof"
git -C "$SCRATCH" push -q origin story/7-1-story-cost
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
BASE_SHA=$(git -C "$SCRATCH" rev-parse origin/staging)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" "$BASE_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
sha, base_sha = sys.argv[3], sys.argv[4]
run = factory / "runs/7-1"
run.mkdir(parents=True, exist_ok=True)
(run / "state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0712-7000-8000-000000000001", "time": "2026-11-07T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "7-1", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(run / "grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0712-7000-8000-000000000010", "time": "2026-11-07T09:02:00Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "7-1", "pr": 51, "sha": sha, "base_sha": base_sha, "grade": "gold",
    "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
dev, validator, review = (
    "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d",
    "8b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e",
)
costs = [
    ("building", "2026-11-07T09:01:00Z", 3.0, 0.0, 10.0),
    ("validating", "2026-11-07T09:02:00Z", 5.0, 1.5, 10.0),
    ("reviewing", "2026-11-07T09:03:00Z", 1.0, 1.5, 11.0),
    ("grading", "2026-11-07T09:04:00Z", 2.5, 1.5, 11.0),
]
lines = []
for index, (state, time, dev_cost, validator_cost, review_cost) in enumerate(costs):
    lines.append(json.dumps({
        "id": f"0199a6f0-0712-7000-8000-{index + 100:012d}", "time": time, "agent": "runner",
        "kind": "cost.reading", "request_id": f"runner:cost:seed:{state}",
        "story_id": "7-1", "state": state,
        "readings": [
            {"session_id": dev, "agent_id": "lab-1-dev", "cost_usd": dev_cost},
            {"session_id": validator, "agent_id": "lab-1-validator", "cost_usd": validator_cost},
            {"session_id": review, "agent_id": "review-lead", "cost_usd": review_cost},
        ],
    }))
(run / "cost.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
for agent_id, session_id, story_id, model, window in (
    ("lab-1-dev", dev, "7-1", "claude-sonnet-5-5", 500000),
    ("lab-1-validator", validator, None, "claude-sonnet-5-5", 500000),
    ("review-lead", review, None, "claude-opus-5-5", 1000000),
):
    where = (
        factory / "labs/lab-1/agents" / agent_id / "sessions.jsonl"
        if agent_id != "review-lead"
        else factory / "agents/review-lead/sessions.jsonl"
    )
    where.parent.mkdir(parents=True, exist_ok=True)
    start = {
        "id": f"0199a6f0-0712-7000-8000-{abs(hash(agent_id)) % 10**12:012d}",
        "time": "2026-11-07T09:00:00Z", "agent": "runner", "kind": "session.started",
        "request_id": f"runner:start:{session_id}", "agent_id": agent_id, "session_id": session_id,
        "resumed": False, "display_name": agent_id, "cwd": f"/tmp/cfuat-37/home/work/{agent_id}",
        "model": model, "effort": "high", "autocompact_window": window, "runtime_sha": sha,
        "transcript": f"/tmp/cfuat-37/home/claude/projects/x/{session_id}.jsonl",
    }
    if story_id is not None:
        start["story_id"] = story_id
    where.write_text(json.dumps(start) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/7-1-story-cost", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Cost of every finished Story"}
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in runs/7-1/state.jsonl runs/7-1/grades.jsonl runs/7-1/cost.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$PLAN"
cat > "$PLAN/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-7
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The daily loop and cost share one design.
    approved_by: 0199a6f0-0712-7000-8000-000000000712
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
git -C "$FACTORY_HOME/work" fetch -q origin
git -C "$FACTORY_HOME/work" worktree add -q "$FACTORY_HOME/work/lab-1/story-7-1" story/7-1-story-cost
# The records and their journal lines are written before the runner restarts; `start-harness.sh`
# kills the old process and starts one that reads the journal from disk, so the seed is not a stray
# change the state commit may archive.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7102-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7102-harness-2.txt"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-7102-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-7102-sha.txt"
cat "$RUN_DIR/evidence/tc-7102-session.txt"
echo "--- verify case line 174: Then** the runner answered and the deploy finished"
_out=$( grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7102-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 174 PASS expected=1"; else echo "VERIFY 174 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 174: Then** the runner answered and the deploy finished"
_out=$( grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7102-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 174 PASS expected=1"; else echo "VERIFY 174 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 175: And** the runner restarted over the seeded home with the rec"
_out=$( grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7102-harness-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "3" ]; then echo "VERIFY 175 PASS expected=3"; else echo "VERIFY 175 FAIL expected=3 observed=$_out rc=$_rc"; fi

echo "--- verify case line 176: And** the Story holds four readings and no summary yet"
_out=$( python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(len(rows), sum(1 for r in rows if r["kind"] == "cost.summary"))' "$FACTORY/runs/7-1/cost.jsonl" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "4 0" ]; then echo "VERIFY 176 PASS expected=4 0"; else echo "VERIFY 176 FAIL expected=4 0 observed=$_out rc=$_rc"; fi
snap 7102-after-1

echo '===== block 2 (case line 180) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-7102-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-7102-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:replay", "action": "merge", "story_id": "7-1", "pr": 51, "sha": "$PR_SHA"}
JSON
cat "$RUN_DIR/evidence/tc-7102-merge.json"
python3 - "$FACTORY/runs/7-1/cost.jsonl" > "$RUN_DIR/evidence/tc-7102-summary.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
summaries = [row for row in rows if row["kind"] == "cost.summary"]
print("summaries", len(summaries))
if len(summaries) == 1:
    summary = summaries[0]
    print("key", summary["request_id"], summary["story_id"])
    print("roles", ",".join(f"{role}={cost}" for role, cost in sorted(summary["by_role"].items())))
    print("overhead", summary["shared_overhead_usd"])
    print("total", summary["total_usd"])
    print("rounds", summary["lab_loops"], summary["review_cycles"])
    print("profiles", summary["profiles"]["dev"], "|", summary["profiles"]["review-lead"])
    print("size", summary["changed_lines"] > 0, summary["changed_files"])
    print("kind", summary["story_kind"])
PY
cat "$RUN_DIR/evidence/tc-7102-summary.txt"
echo "--- verify case line 207: Then** the merge landed"
_out=$( python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"].get("outcome", "").split()[0])' "$RUN_DIR/evidence/tc-7102-merge.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "ok PR" ]; then echo "VERIFY 207 PASS expected=ok PR"; else echo "VERIFY 207 FAIL expected=ok PR observed=$_out rc=$_rc"; fi

echo "--- verify case line 208: And** the Story's cost log holds exactly one summary, keyed "
_out=$( grep -c '^summaries 1$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 208 PASS expected=1"; else echo "VERIFY 208 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 208: And** the Story's cost log holds exactly one summary, keyed "
_out=$( grep -c '^key runner:cost-summary:7-1 7-1$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 208 PASS expected=1"; else echo "VERIFY 208 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 209: And** the Dev Agent's cost is the two positive steps only, b"
_out=$( grep -c '^roles dev=3.5,review-lead=1.0,validator=1.5$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 209 PASS expected=1"; else echo "VERIFY 209 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 210: And** no day had shared cost, so the overhead is zero"
_out=$( grep -c '^overhead 0.0$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 210 PASS expected=1"; else echo "VERIFY 210 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 211: And** the total adds the three Roles and the overhead"
_out=$( grep -c '^total 6.0$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 211 PASS expected=1"; else echo "VERIFY 211 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 212: And** the summary names the rounds the run spent"
_out=$( grep -c '^rounds 0 0$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 212 PASS expected=1"; else echo "VERIFY 212 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 213: And** each Role's Profile is the one its session launched wi"
_out=$( grep -c '^profiles claude-sonnet-5-5 / high / 500K | claude-opus-5-5 / high / 1M$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 213 PASS expected=1"; else echo "VERIFY 213 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 214: And** the change is measured against the branch point"
_out=$( grep -c '^size True 3$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 214 PASS expected=1"; else echo "VERIFY 214 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 215: And** the Story kind comes from the plan"
_out=$( grep -c '^kind feature$' "$RUN_DIR/evidence/tc-7102-summary.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 215 PASS expected=1"; else echo "VERIFY 215 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7102-after-2

echo '===== block 3 (case line 219) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-7102-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-7102-merge-again.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:replay", "action": "merge", "story_id": "7-1", "pr": 51, "sha": "$PR_SHA"}
JSON
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(len([r for r in rows if r["kind"] == "cost.summary"]))' \
  "$FACTORY/runs/7-1/cost.jsonl" > "$RUN_DIR/evidence/tc-7102-replay.txt"
cat "$RUN_DIR/evidence/tc-7102-merge-again.json" "$RUN_DIR/evidence/tc-7102-replay.txt"
echo "--- verify case line 231: Then** the replay answers from the first outcome"
_out=$( grep -c 'already merged' "$RUN_DIR/evidence/tc-7102-merge-again.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 231 PASS expected=1"; else echo "VERIFY 231 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 232: And** the Story still holds one summary"
_out=$( grep -c '^1$' "$RUN_DIR/evidence/tc-7102-replay.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 232 PASS expected=1"; else echo "VERIFY 232 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7102-after-3


echo "--- diag: replay answer with a fresh request id"
cat "$RUN_DIR/evidence/diag-7102-replay-fresh.json"
snap diag-7102-after
rm -rf /tmp/cfuat-37/scratch-7102
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh" > "$RUN_DIR/evidence/diag-7102-stop.txt" 2>&1
echo DIAG_DONE
