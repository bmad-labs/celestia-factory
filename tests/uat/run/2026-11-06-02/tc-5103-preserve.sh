#!/bin/bash
# TC-5.10-03 run script: case bash blocks in order, verify commands after each, one process.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-5107/preserve-03
cd "$PROJECT_ROOT" || exit 1
mkdir -p "$RUN_DIR/evidence"

echo "===== BLOCK GIVEN ====="
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5103-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SPEC=".ai-aftifacts/specs/spec-billing/stories/3-export.md"
SCRATCH=/tmp/cfuat-37/scratch-5103
mkdir -p "$SCRATCH"
cat > /tmp/cfuat-37/plan-5103.yaml <<'YAML'
version: 1
work_units:
  - id: spec-billing
    flow: quick
    path: .ai-aftifacts/specs/spec-billing/SPEC.md
    reason: One spec folder covers billing.
    approved_by: 0199a6f0-0510-7000-8000-000000000001
stories:
  - id: billing.3
    unit: spec-billing
    title: Export invoices
    kind: feature
    depends_on: []
    touches:
      - src/billing/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-9
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
YAML
git clone -q "$UAT_ORIGIN" "$SCRATCH/repo"
git -C "$SCRATCH/repo" checkout -q staging
mkdir -p "$SCRATCH/repo/.ai-aftifacts/implementation-artifacts"
cp /tmp/cfuat-37/plan-5103.yaml "$SCRATCH/repo/$PLAN"
git -C "$SCRATCH/repo" add --all
git -C "$SCRATCH/repo" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: billing approved"
git -C "$SCRATCH/repo" push -q origin staging
git -C "$SCRATCH/repo" checkout -q -b plan/billing-spec
mkdir -p "$SCRATCH/repo/.ai-aftifacts/specs/spec-billing/stories"
printf -- "---\ntitle: 'billing.3 Export invoices'\nstatus: 'ready-for-dev'\n---\n\n## Acceptance\n" > "$SCRATCH/repo/$SPEC"
git -C "$SCRATCH/repo" add --all
git -C "$SCRATCH/repo" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: refine the export spec"
git -C "$SCRATCH/repo" push -q origin plan/billing-spec
PR_SHA=$(git -C "$SCRATCH/repo" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
run = factory / "runs/billing.3/state.jsonl"
run.parent.mkdir(parents=True, exist_ok=True)
run.write_text(json.dumps({
    "id": "0199a6f0-0510-7000-8000-000000000040", "time": "2026-11-06T09:20:00Z",
    "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "seed:5103:building",
    "story_id": "billing.3", "from": "claimed", "to": "building", "lab_id": "lab-1", "sha": sha,
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0510-7000-8000-000000000041", "time": "2026-11-06T09:20:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:5103",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-5103",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "plan/billing-spec", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Plan: refine the export spec"}
state["merges"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in "runs/billing.3/state.jsonl" "reviews/51/$PR_SHA.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The records and their journal lines are written while the runner is down; `start-harness.sh`
# kills the running process and starts one that reads the journal from disk, so the seed is not
# a stray change and is not archived.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5103-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5103-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5103-sha.txt"

echo "===== CHECK given.1 last run state (expect building) ====="
python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"])' "$FACTORY/runs/billing.3/state.jsonl"
echo "===== CHECK given.2 branch diff name-only (expect .ai-aftifacts/specs/spec-billing/stories/3-export.md) ====="
git --git-dir "$UAT_ORIGIN" diff --name-only staging plan/billing-spec
echo "===== CHECK given.3 restart socket_exit=0 count (expect 1) ====="
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5103-restart.txt"

echo "===== BLOCK WHEN (merge request) ====="
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5103-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5103-refused.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "spec-billing"}
JSON
cat "$RUN_DIR/evidence/tc-5103-refused.json"

echo "===== CHECK refused.1 status/state/code (expect: ok accepted CF401) ====="
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["state"], d["data"]["code"])' "$RUN_DIR/evidence/tc-5103-refused.json"
echo "===== CHECK refused.2 request.refused record (expect: True CF401 True True True) ====="
python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); r=[json.loads(l) for l in open(sys.argv[2]) if json.loads(l)["kind"] == "request.refused"][-1]; print(r["request_ref"] == a["data"]["request_record_id"], r["code"], "Bronze" in r["message"], "billing.3" in r["message"], ".ai-aftifacts/specs/spec-billing/stories/3-export.md" in r["message"])' "$RUN_DIR/evidence/tc-5103-refused.json" "$FACTORY/requests.jsonl"
echo "===== CHECK refused.3 merges count (expect 0) ====="
python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["merges"]))' "$UAT_GH_STATE"
echo "===== CHECK refused.4 no grades.jsonl (expect 0) ====="
test ! -e "$FACTORY/runs/billing.3/grades.jsonl"; echo $?
echo "===== CHECK refused.5 plan approved_by count on branch (expect 1) ====="
git --git-dir "$UAT_ORIGIN" show plan/billing-spec:$PLAN | grep -c approved_by

echo "===== END ====="
echo "===== PRESERVE RECORDS ====="
cp "$FACTORY/requests.jsonl" "$RUN_DIR/evidence/tc-5103-requests.jsonl" 2>/dev/null || echo "no requests.jsonl"
cp "$FACTORY/decisions.jsonl" "$RUN_DIR/evidence/tc-5103-decisions.jsonl" 2>/dev/null || echo "no decisions.jsonl"
cp "$RUN_DIR/evidence/gh-calls.jsonl" "$RUN_DIR/evidence/tc-5103-gh-calls.jsonl" 2>/dev/null || true
git --git-dir "$UAT_ORIGIN" for-each-ref --format="%(refname) %(objectname)" > "$RUN_DIR/evidence/tc-5103-refs.txt"
git --git-dir "$UAT_ORIGIN" show staging:$PLAN > "$RUN_DIR/evidence/tc-5103-staging-plan.yaml" 2>/dev/null || echo "no staging plan"
ls "$FACTORY" > "$RUN_DIR/evidence/tc-5103-factory-files.txt"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "===== END ====="
