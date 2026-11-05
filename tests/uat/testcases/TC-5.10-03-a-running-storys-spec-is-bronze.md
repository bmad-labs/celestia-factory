# TC-5.10-03: A Plan PR that changes a running Story's spec is Bronze

Proves Story 5.10 acceptance criterion 3's refusal half (`epics.md:1680-1681`, FR-5, AD-20, AD-16): a Plan
PR that changes the spec of a Story whose run is `building` is refused `CF401`, the message names Bronze,
the Story and the spec path, nothing merges, and no `grade.pr` is written.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds a
quick-flow plan whose one unit is approved; the `plan/billing-spec` branch adds
`.ai-aftifacts/specs/spec-billing/stories/3-export.md`; Story `billing.3` is at `building`.

**Harness gate**: Control YES — the real runner, the real `celestia request` CLI and a scratch `git`
origin on the VM. Observation YES — `requests.jsonl`, the stand-in `gh` call log, `origin`'s refs and the
absence of a `grades.jsonl`. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.10-03: The running Story blocks the spec change

**Priority**: Critical
**Design Ref**: `shared/domain/rules/plan_change.py` `running_specs` and `story_of_spec`;
`modules/delivery/usecases/execute_request_usecase.py` `_merge_inside`; `ARCHITECTURE-SPINE.md:229`;
FR-5; AD-20

**Given** a harness home, an approved quick plan, a spec file on the Plan branch, and `billing.3` at `building`  
```bash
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
```  
**Then** the run log ends at `building` and the branch adds one spec file (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"])' "$FACTORY/runs/billing.3/state.jsonl"` prints `building`; `git --git-dir "$UAT_ORIGIN" diff --name-only staging plan/billing-spec` prints `.ai-aftifacts/specs/spec-billing/stories/3-export.md`)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5103-restart.txt"` prints `1`)  

**When** the Delivery Manager asks for the merge  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5103-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5103-refused.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "spec-billing"}
JSON
cat "$RUN_DIR/evidence/tc-5103-refused.json"
```  
**Then** the answer is `accepted` with `CF401` in its `data` (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["state"], d["data"]["code"])' "$RUN_DIR/evidence/tc-5103-refused.json"` prints `ok accepted CF401`)  
**And** the `request.refused` record carries the same refusal and names Bronze, the Story and the spec path (verify: `python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); r=[json.loads(l) for l in open(sys.argv[2]) if json.loads(l)["kind"] == "request.refused"][-1]; print(r["request_ref"] == a["data"]["request_record_id"], r["code"], "Bronze" in r["message"], "billing.3" in r["message"], ".ai-aftifacts/specs/spec-billing/stories/3-export.md" in r["message"])' "$RUN_DIR/evidence/tc-5103-refused.json" "$FACTORY/requests.jsonl"` prints `True CF401 True True True`)  
**And** nothing merged (verify: `python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["merges"]))' "$UAT_GH_STATE"` prints `0`)  
**And** no `grade.pr` was written for the Story (verify: `test ! -e "$FACTORY/runs/billing.3/grades.jsonl"; echo $?` prints `0`)  
**And** the plan still holds one `approved_by:` line (verify: `git --git-dir "$UAT_ORIGIN" show plan/billing-spec:$PLAN | grep -c approved_by` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5103 /tmp/cfuat-37/plan-5103.yaml
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
