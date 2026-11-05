set -u
export RUN_DIR=/Users/admin/uat-5106/tc-5101
export PROJECT_ROOT=/Users/admin/celestia-factory
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"
cd "$PROJECT_ROOT"

echo "===== PRECONDITION: no scratch home ====="
test ! -e /tmp/cfuat-37; echo "no_scratch=$?"

echo "===== GIVEN ====="
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5101-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-5101
mkdir -p "$SCRATCH"
cat > /tmp/cfuat-37/plan-approved.yaml <<'YAML'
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
git clone -q "$UAT_ORIGIN" "$SCRATCH/repo"
git -C "$SCRATCH/repo" checkout -q staging
mkdir -p "$SCRATCH/repo/.ai-aftifacts/implementation-artifacts"
cp /tmp/cfuat-37/plan-approved.yaml "$SCRATCH/repo/$PLAN"
git -C "$SCRATCH/repo" add --all
git -C "$SCRATCH/repo" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: epic-5 approved"
git -C "$SCRATCH/repo" push -q origin staging
git -C "$SCRATCH/repo" checkout -q -b plan/epic-5
sed -i '' 's/The first Story/The first Story, revised/' "$SCRATCH/repo/$PLAN"
git -C "$SCRATCH/repo" add --all
git -C "$SCRATCH/repo" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: revise 5-1"
git -C "$SCRATCH/repo" push -q origin plan/epic-5
PR_SHA=$(git -C "$SCRATCH/repo" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0510-7000-8000-000000000010", "time": "2026-11-06T09:00:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:5101",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-5101",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "plan/epic-5", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Plan: revise 5-1"}
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
grep -qx "reviews/51/$PR_SHA.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "reviews/51/$PR_SHA.json" >> "$FACTORY_HOME/registry/write-journal.txt"
# The records and their journal lines are written while the runner is down; `start-harness.sh`
# kills the running process and starts one that reads the journal from disk, so the seed is not
# a stray change and is not archived.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5101-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5101-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5101-sha.txt"
git -C "$FACTORY_HOME/work" fetch -q origin

echo "===== THEN (given) ====="
echo "[1] branch changes (expect the plan path)"
git --git-dir "$UAT_ORIGIN" diff --name-only staging plan/epic-5
echo "[2] approved_by count on branch plan (expect 1)"
git --git-dir "$UAT_ORIGIN" show plan/epic-5:$PLAN | grep -c approved_by
echo "[3] restart socket_exit count (expect 1)"
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5101-restart.txt"

echo "===== WHEN ====="
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5101-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5101-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-5"}
JSON
python3 - "$UAT_GH_STATE" "$FACTORY" "$PR_SHA" > "$RUN_DIR/evidence/tc-5101-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
factory = pathlib.Path(sys.argv[2])
merge = state["merges"][-1]
check = state["check_runs"][-1]
print("merges", len(state["merges"]), "checks", len(state["check_runs"]))
print("argv", merge["argv"])
print("check", check["name"], check["head_sha"], check["external_id"], check["output"]["title"])
print("decisions", (factory / "decisions.jsonl").exists())
PY
cat "$RUN_DIR/evidence/tc-5101-merge.json" "$RUN_DIR/evidence/tc-5101-facts.txt"

echo "===== THEN (when) ====="
echo "[4] response status/outcome (expect: ok PR 51 squash-merged to staging with epic-5 reviewed by the Review Lead)"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["outcome"])' "$RUN_DIR/evidence/tc-5101-merge.json"
echo "[5] merged head == request SHA (expect 0)"
python3 -c 'import json,sys; a=json.load(open(sys.argv[1]))["merges"][-1]["argv"]; print(a[a.index("--match-head-commit")+1])' "$UAT_GH_STATE" | grep -qx "$PR_SHA"; echo $?
echo "[6] factory/graded names unit reviewed (expect 0)"
grep -q "^check factory/graded $PR_SHA merge:51:$PR_SHA epic-5 reviewed$" "$RUN_DIR/evidence/tc-5101-facts.txt"; echo $?
echo "[7] no Decision Record (expect 0)"
grep -q '^decisions False$' "$RUN_DIR/evidence/tc-5101-facts.txt"; echo $?
echo "[8] merged staging approved_by count (expect 1)"
git --git-dir "$UAT_ORIGIN" show staging:$PLAN | grep -c approved_by
echo "[9] DM inbox request-outcome count (expect 1)"
echo '{}' | celestia inbox > "$RUN_DIR/evidence/tc-5101-inbox.json" 2>&1; python3 -c 'import json,sys; items=json.load(open(sys.argv[1]))["data"]["items"]; print(sum(1 for item in items if item["item"] == "request-outcome"))' "$RUN_DIR/evidence/tc-5101-inbox.json"

echo "===== EXTRA OBSERVATION ====="
echo "[x] requests.jsonl"
cat "$FACTORY_HOME/gate/state/.factory/requests.jsonl" 2>/dev/null | tail -5
echo "[x] gh call log tail"
tail -8 "$UAT_GH_LOG" 2>/dev/null
echo "[x] staging log"
git --git-dir "$UAT_ORIGIN" log --oneline -3 staging

echo "[x] archive records"
git --git-dir "$UAT_ORIGIN" for-each-ref --format='%(refname) %(objectname)' > "$RUN_DIR/evidence/origin-refs.txt" 2>&1
git --git-dir "$UAT_ORIGIN" show staging:$PLAN > "$RUN_DIR/evidence/staging-plan.yaml" 2>&1
cp "$FACTORY_HOME/gate/state/.factory/requests.jsonl" "$RUN_DIR/evidence/requests.jsonl" 2>/dev/null
if [ -e "$FACTORY_HOME/gate/state/.factory/decisions.jsonl" ]; then
  cp "$FACTORY_HOME/gate/state/.factory/decisions.jsonl" "$RUN_DIR/evidence/decisions.jsonl"
else
  echo "absent" > "$RUN_DIR/evidence/decisions-absent.txt"
fi
ls "$RUN_DIR/evidence"
