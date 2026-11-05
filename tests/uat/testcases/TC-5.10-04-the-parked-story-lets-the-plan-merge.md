# TC-5.10-04: After the DM parks the Story, the Plan PR merges

Proves Story 5.10 acceptance criterion 3's merge half (`epics.md:1680-1681`, FR-5, AD-20, AD-16): once the
named Story is `parked`, the same Plan PR and head SHA merge on the Review Lead's verdict, because a
parked Story holds nothing.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds the
approved quick plan, the `plan/billing-spec` branch adds the spec, and Story `billing.3` moved
`building → parked` by the Delivery Manager before the request.

**Harness gate**: Control YES — the real runner, the real `celestia request` CLI and a scratch `git`
origin on the VM. Observation YES — the stand-in `gh` call log, `origin`'s refs and the DM's inbox.
Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.10-04: The parked Story lets the spec change land

**Priority**: Critical
**Design Ref**: `shared/domain/rules/plan_change.py` `running_specs`; `shared/domain/enums/run_state.py`
`RUNNING_STATES`; `modules/delivery/usecases/execute_request_usecase.py` `_merge_inside`;
`ARCHITECTURE-SPINE.md:229`; FR-5; AD-20

**Given** a harness home, the approved quick plan, the spec on the Plan branch, and `billing.3` at `parked`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5104-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-5104
mkdir -p "$SCRATCH"
cat > /tmp/cfuat-37/plan-5104.yaml <<'YAML'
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
cp /tmp/cfuat-37/plan-5104.yaml "$SCRATCH/repo/$PLAN"
git -C "$SCRATCH/repo" add --all
git -C "$SCRATCH/repo" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: billing approved"
git -C "$SCRATCH/repo" push -q origin staging
git -C "$SCRATCH/repo" checkout -q -b plan/billing-spec
mkdir -p "$SCRATCH/repo/.ai-aftifacts/specs/spec-billing/stories"
printf -- "---\ntitle: 'billing.3 Export invoices'\nstatus: 'ready-for-dev'\n---\n\n## Acceptance\n" > "$SCRATCH/repo/.ai-aftifacts/specs/spec-billing/stories/3-export.md"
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
    "id": "0199a6f0-0510-7000-8000-000000000050", "time": "2026-11-06T09:30:00Z",
    "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "seed:5104:building",
    "story_id": "billing.3", "from": "claimed", "to": "building", "lab_id": "lab-1", "sha": sha,
}) + "\n" + json.dumps({
    "id": "0199a6f0-0510-7000-8000-000000000051", "time": "2026-11-06T09:31:00Z",
    "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "seed:5104:parked",
    "story_id": "billing.3", "from": "building", "to": "parked",
    "reason": "The Plan PR 51 changes this Story's spec.",
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0510-7000-8000-000000000052", "time": "2026-11-06T09:31:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:5104",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-5104",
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
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5104-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5104-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5104-sha.txt"
```  
**Then** the Story's last move is `parked` (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"])' "$FACTORY/runs/billing.3/state.jsonl"` prints `parked`)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5104-restart.txt"` prints `1`)  

**When** the Delivery Manager asks for the merge again, at the same SHA  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5104-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5104-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "spec-billing"}
JSON
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-5104-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
merge = state["merges"][-1]
check = state["check_runs"][-1]
print("merges", len(state["merges"]))
print("check", check["name"], check["head_sha"], check["external_id"], check["output"]["title"])
print("head", merge["argv"][merge["argv"].index("--match-head-commit") + 1])
PY
cat "$RUN_DIR/evidence/tc-5104-merge.json" "$RUN_DIR/evidence/tc-5104-facts.txt"
```  
**Then** the request is accepted and one merge lands (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["outcome"])' "$RUN_DIR/evidence/tc-5104-merge.json"` prints `ok PR 51 squash-merged to staging with spec-billing reviewed by the Review Lead`)  
**And** the merge is at the request SHA, so no approval commit was pushed (verify: `grep -qx "head $PR_SHA" "$RUN_DIR/evidence/tc-5104-facts.txt"; echo $?` prints `0`)  
**And** `factory/graded` names the unit as reviewed (verify: `grep -q "^check factory/graded $PR_SHA merge:51:$PR_SHA spec-billing reviewed$" "$RUN_DIR/evidence/tc-5104-facts.txt"; echo $?` prints `0`)  
**And** the merged `staging` holds the spec file (verify: `git --git-dir "$UAT_ORIGIN" cat-file -e "staging:.ai-aftifacts/specs/spec-billing/stories/3-export.md"; echo $?` prints `0`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5104 /tmp/cfuat-37/plan-5104.yaml
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
