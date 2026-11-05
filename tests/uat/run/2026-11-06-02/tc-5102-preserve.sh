#!/bin/bash
# TC-5.10-02 run script: case bash blocks in order, verify commands after each, one process.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-5107/preserve-02
cd "$PROJECT_ROOT" || exit 1
mkdir -p "$RUN_DIR/evidence"

echo "===== BLOCK GIVEN ====="
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5102-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-5102
mkdir -p "$SCRATCH"
cat > /tmp/cfuat-37/plan-5102-approved.yaml <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0510-7000-8000-000000000001
stories:
  - id: 5-1
    unit: epic-5
    title: The first Story
    kind: feature
    depends_on: []
    touches:
      - src/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-1
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
YAML
cat > /tmp/cfuat-37/plan-5102.yaml <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0510-7000-8000-000000000001
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The next Epic.
stories:
  - id: 5-1
    unit: epic-5
    title: The first Story
    kind: feature
    depends_on: []
    touches:
      - src/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-1
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  - id: 6-1
    unit: epic-6
    title: The new Epic's first Story
    kind: feature
    depends_on: []
    touches:
      - docs/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-2
        sha256: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
YAML
git clone -q "$UAT_ORIGIN" "$SCRATCH/repo"
git -C "$SCRATCH/repo" checkout -q staging
mkdir -p "$SCRATCH/repo/.ai-aftifacts/implementation-artifacts"
cp /tmp/cfuat-37/plan-5102-approved.yaml "$SCRATCH/repo/$PLAN"
git -C "$SCRATCH/repo" add --all
git -C "$SCRATCH/repo" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: epic-5 approved"
git -C "$SCRATCH/repo" push -q origin staging
git -C "$SCRATCH/repo" checkout -q -b plan/epic-6
cp /tmp/cfuat-37/plan-5102.yaml "$SCRATCH/repo/$PLAN"
git -C "$SCRATCH/repo" add --all
git -C "$SCRATCH/repo" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: add epic-6"
git -C "$SCRATCH/repo" push -q origin plan/epic-6
PR_SHA=$(git -C "$SCRATCH/repo" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0510-7000-8000-000000000020", "time": "2026-11-06T09:10:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:5102",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-5102",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "plan/epic-6", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Plan: add epic-6"}
state["merges"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
grep -qx "reviews/51/$PR_SHA.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "reviews/51/$PR_SHA.json" >> "$FACTORY_HOME/registry/write-journal.txt"
# The records and their journal lines are written while the runner is down; `start-harness.sh`
# kills the running process and starts one that reads the journal from disk, so the seed is not
# a stray change and is not archived.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5102-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5102-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5102-sha.txt"

echo "===== CHECK given.1 head plan approved_by count (expect 1) ====="
git --git-dir "$UAT_ORIGIN" show plan/epic-6:$PLAN | grep -c approved_by
echo "===== CHECK given.2 restart socket_exit=0 count (expect 1) ====="
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5102-restart.txt"

echo "===== BLOCK WHEN-1 (merge, no Decision Record) ====="
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5102-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5102-refused.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
cat "$RUN_DIR/evidence/tc-5102-refused.json"

echo "===== CHECK refused.1 status/state/code (expect: ok accepted CF401) ====="
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["state"], d["data"]["code"])' "$RUN_DIR/evidence/tc-5102-refused.json"
echo "===== CHECK refused.2 request.refused record (expect: True CF401 True) ====="
python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); r=[json.loads(l) for l in open(sys.argv[2]) if json.loads(l)["kind"] == "request.refused"][-1]; print(r["request_ref"] == a["data"]["request_record_id"], r["code"], "adds work unit epic-6" in r["message"])' "$RUN_DIR/evidence/tc-5102-refused.json" "$FACTORY/requests.jsonl"
echo "===== CHECK refused.3 merges count (expect 0) ====="
python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["merges"]))' "$UAT_GH_STATE"

echo "===== BLOCK WHEN-2 (Decision Record, merge again) ====="
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5102-sha.txt")
python3 - "$FACTORY" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, sha = pathlib.Path(sys.argv[1]), sys.argv[2]
(factory / "decisions.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0510-7000-8000-000000000030", "time": "2026-11-06T09:12:00Z",
    "agent": "po", "kind": "decision.recorded", "request_id": "po:decision:5102",
    "subject": "new-epic", "question": "Approve the Epic 6 plan?",
    "user_words": "Yes, add Epic 6.", "where": "https://github.com/acme/uat37/pull/51",
    "pr": 51, "sha": sha, "work_unit": "epic-6",
    "copy_url": "https://github.com/acme/uat37/pull/51#issuecomment-5102",
}) + "\n", encoding="utf-8")
PY
grep -qx "decisions.jsonl" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "decisions.jsonl" >> "$FACTORY_HOME/registry/write-journal.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5102-restart2.txt" 2>&1
celestia request <<JSON > "$RUN_DIR/evidence/tc-5102-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:2", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
cat "$RUN_DIR/evidence/tc-5102-merge.json"

echo "===== CHECK merge.1 restart2 socket_exit=0 count (expect 1) ====="
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5102-restart2.txt"
echo "===== CHECK merge.2 status + squash-merged outcome (expect: ok True) ====="
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["outcome"].startswith("PR 51 squash-merged"))' "$RUN_DIR/evidence/tc-5102-merge.json"
echo "===== CHECK merge.3 staging approved_by count (expect 2) ====="
git --git-dir "$UAT_ORIGIN" show staging:$PLAN | grep -c approved_by
echo "===== CHECK merge.4 staging names Decision Record id (expect 0) ====="
git --git-dir "$UAT_ORIGIN" show staging:$PLAN | grep -q "0199a6f0-0510-7000-8000-000000000030"; echo $?
echo "===== CHECK merge.5 commit count PR_SHA..plan/epic-6 (expect 1) ====="
git --git-dir "$UAT_ORIGIN" rev-list --count "$PR_SHA"..plan/epic-6

echo "===== END ====="
echo "===== PRESERVE RECORDS ====="
cp "$FACTORY/requests.jsonl" "$RUN_DIR/evidence/tc-5102-requests.jsonl" 2>/dev/null || echo "no requests.jsonl"
cp "$FACTORY/decisions.jsonl" "$RUN_DIR/evidence/tc-5102-decisions.jsonl" 2>/dev/null || echo "no decisions.jsonl"
cp "$RUN_DIR/evidence/gh-calls.jsonl" "$RUN_DIR/evidence/tc-5102-gh-calls.jsonl" 2>/dev/null || true
git --git-dir "$UAT_ORIGIN" for-each-ref --format="%(refname) %(objectname)" > "$RUN_DIR/evidence/tc-5102-refs.txt"
git --git-dir "$UAT_ORIGIN" show staging:$PLAN > "$RUN_DIR/evidence/tc-5102-staging-plan.yaml" 2>/dev/null || echo "no staging plan"
ls "$FACTORY" > "$RUN_DIR/evidence/tc-5102-factory-files.txt"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "===== END ====="
