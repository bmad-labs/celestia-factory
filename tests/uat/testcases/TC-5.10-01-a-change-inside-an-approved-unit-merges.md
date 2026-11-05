# TC-5.10-01: A change inside an approved work unit merges on the verdict

Proves Story 5.10 acceptance criterion 1 (`epics.md:1673-1675`, FR-5, AD-16, D29): a Plan PR that changes
only Stories of a work unit that already holds `approved_by:` merges on the Review Lead's `approve`
verdict at its head SHA, with no Decision Record and no approval commit.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds a
plan whose one work unit is approved; the `plan/epic-5` branch revises one Story title; the stand-in `gh`
holds the PR and its merge; the verdict file is seeded as an earlier Review Lead call wrote it.

**Harness gate**: Control YES — the case drives the real runner, the real `celestia request` CLI and a
scratch `git` origin on the VM; no desktop click is needed. Observation YES — it reads the stand-in `gh`
call log, `origin`'s refs and files, `requests.jsonl` and the DM's inbox, never the product's own report.
Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.10-01: The revision inside the unit merges with no Decision Record

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/execute_request_usecase.py` `_merge_plan` and `_merge_inside`;
`shared/domain/rules/plan_change.py` `stay_refusal`; `03-ingress-api/rpc/agent.review.verdict.md` "Plan PR";
`ARCHITECTURE-SPINE.md:229`; FR-5; AD-16

**Given** a harness home, `staging` with an approved `epic-5` plan, and a `plan/epic-5` PR that revises one Story title  
```bash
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
```  
**Then** the branch changes only the plan and the plan holds one `approved_by:` line (verify: `git --git-dir "$UAT_ORIGIN" diff --name-only staging plan/epic-5` prints `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`; `git --git-dir "$UAT_ORIGIN" show plan/epic-5:$PLAN | grep -c approved_by` prints `1`)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5101-restart.txt"` prints `1`)  

**When** the Delivery Manager asks for the merge with no `story_id`  
```bash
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
```  
**Then** the request is accepted and one merge lands (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["outcome"])' "$RUN_DIR/evidence/tc-5101-merge.json"` prints `ok PR 51 squash-merged to staging with epic-5 reviewed by the Review Lead`)  
**And** the merge names the request SHA as its head, so the gate pushed no approval commit (verify: `python3 -c 'import json,sys; a=json.load(open(sys.argv[1]))["merges"][-1]["argv"]; print(a[a.index("--match-head-commit")+1])' "$UAT_GH_STATE" | grep -qx "$PR_SHA"; echo $?` prints `0`)  
**And** `factory/graded` names the unit as reviewed (verify: `grep -q "^check factory/graded $PR_SHA merge:51:$PR_SHA epic-5 reviewed$" "$RUN_DIR/evidence/tc-5101-facts.txt"; echo $?` prints `0`)  
**And** no Decision Record was written (verify: `grep -q '^decisions False$' "$RUN_DIR/evidence/tc-5101-facts.txt"; echo $?` prints `0`)  
**And** the merged plan still holds one `approved_by:` line (verify: `git --git-dir "$UAT_ORIGIN" show staging:$PLAN | grep -c approved_by` prints `1`)  
**And** the DM's inbox holds one `request-outcome` item (verify: `echo '{}' | celestia inbox > "$RUN_DIR/evidence/tc-5101-inbox.json" 2>&1; python3 -c 'import json,sys; items=json.load(open(sys.argv[1]))["data"]["items"]; print(sum(1 for item in items if item["item"] == "request-outcome"))' "$RUN_DIR/evidence/tc-5101-inbox.json"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5101 /tmp/cfuat-37/plan-approved.yaml
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
