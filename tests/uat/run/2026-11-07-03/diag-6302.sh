#!/bin/bash
# Diagnosis only, not a case: TC-6.3-02's own steps with the one missing `mkdir -p` added before it
# writes the plan into the gate's `merge/` worktree. Prints the DM notice facts and the replay answer,
# so the failure is attributed either to that missing folder or to the product.
set -u
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-03/tc-6302-diag
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/diag-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN_DIR="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
echo "plan_dir_before=$([ -d "$PLAN_DIR" ]; echo $?)" > "$RUN_DIR/evidence/diag-plan-dir.txt"
git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only staging \
  | grep -c '^\.ai-aftifacts/implementation-artifacts/' >> "$RUN_DIR/evidence/diag-plan-dir.txt" 2>&1
cat "$RUN_DIR/evidence/diag-plan-dir.txt"
SCRATCH=/tmp/cfuat-37/scratch-6302diag
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-7-merge-proof origin/staging
RECORDS="$SCRATCH/.ai-aftifacts/implementation-artifacts"
mkdir -p "$RECORDS" "$SCRATCH/src"
cat > "$RECORDS/spec-5-7-merge-proof.md" <<'MD'
---
title: '5.7 Gold PRs merge to staging'
status: 'in-review'
---

## Tasks & Acceptance
MD
printf 'MERGE = True\n' > "$SCRATCH/src/merge_proof.py"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-7: the merge proof"
git -C "$SCRATCH" push -q origin story/5-7-merge-proof
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
mkdir -p "$PLAN_DIR"
cat > "$PLAN_DIR/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The plan's first unit.
    approved_by: 0199a6f0-0632-7000-8000-000000000001
stories:
  - id: 5-7
    unit: epic-5
    title: Gold PRs merge to staging
    kind: feature
    depends_on: []
    touches: ["src/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-7
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
(factory / "runs/5-7").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-7/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0632-7000-8000-000000000007", "time": "2026-11-07T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0632-7000-8000-000000000008", "time": "2026-11-07T09:02:30Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-7", "pr": 51, "sha": sha, "base_sha": sha, "grade": "gold",
    "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-7-merge-proof", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Gold PRs merge to staging"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in runs/5-7/state.jsonl runs/5-7/grades.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/diag-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/diag-dm-session.txt" 2>&1
celestia request <<JSON > "$RUN_DIR/evidence/diag-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:6302", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
sleep 8
python3 - "$FACTORY" > "$RUN_DIR/evidence/diag-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in
        (factory / "agents/delivery-manager/inbox.jsonl").read_text(encoding="utf-8").splitlines()]
items = [row for row in rows if row.get("kind") == "inbox.item" and row.get("item") == "notice"]
print("items", len(items))
for item in items:
    print("id", item["request_id"])
    print("summary", item["summary"])
    print("ref", item["ref"])
PY
celestia request <<JSON > "$RUN_DIR/evidence/diag-replay.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:replay", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
sleep 3
cat "$RUN_DIR/evidence/diag-merge.json" "$RUN_DIR/evidence/diag-facts.txt" "$RUN_DIR/evidence/diag-replay.json"
"$HARNESS/stop-harness.sh"
