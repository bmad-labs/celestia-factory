# TC-5.10-02: A Plan PR that adds a work unit still needs a Decision Record

Proves Story 5.10 acceptance criterion 2 (`epics.md:1677-1678`, FR-5, AD-16): a Plan PR that adds a work
unit is refused `CF401` with no Decision Record, and merges once one names the new unit and its head SHA,
with the gate's one `approved_by:` commit.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds an
approved `epic-5` plan; the `plan/epic-6` branch adds `epic-6` and its first Story; the Review Lead's
verdict approves the head.

**Harness gate**: Control YES — the real runner, the real `celestia request` CLI and a scratch `git`
origin on the VM. Observation YES — the stand-in `gh` call log, `origin`'s refs and files, and the DM's
inbox. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.10-02: The new unit waits for the User's record and then merges

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/execute_request_usecase.py` `_merge_plan` and `_approval`;
`shared/domain/rules/plan_change.py` `stay_refusal`; `shared/domain/rules/decision.py` `approves_plan`;
`ARCHITECTURE-SPINE.md:229`; FR-5; AD-16

**Given** a harness home, `staging` with an approved `epic-5` plan, and a `plan/epic-6` PR that adds a unit  
```bash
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
```  
**Then** the head plan holds a unit with no `approved_by:` (verify: `git --git-dir "$UAT_ORIGIN" show plan/epic-6:$PLAN | grep -c approved_by` prints `1`, the `epic-5` line alone)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5102-restart.txt"` prints `1`)  

**When** the Delivery Manager asks for the merge with no Decision Record  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5102-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5102-refused.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
cat "$RUN_DIR/evidence/tc-5102-refused.json"
```  
**Then** the answer is `accepted` with `CF401` in its `data` (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["state"], d["data"]["code"])' "$RUN_DIR/evidence/tc-5102-refused.json"` prints `ok accepted CF401`)  
**And** the `request.refused` record carries the same refusal and names the added unit (verify: `python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); r=[json.loads(l) for l in open(sys.argv[2]) if json.loads(l)["kind"] == "request.refused"][-1]; print(r["request_ref"] == a["data"]["request_record_id"], r["code"], "adds work unit epic-6" in r["message"])' "$RUN_DIR/evidence/tc-5102-refused.json" "$FACTORY/requests.jsonl"` prints `True CF401 True`)  
**And** nothing merged (verify: `python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["merges"]))' "$UAT_GH_STATE"` prints `0`)  

**When** the PO records the User's answer for `epic-6` at that SHA and the DM asks again  
```bash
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
```  
**Then** the runner restarted over the home with the Decision Record journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5102-restart2.txt"` prints `1`)  
**And** the merge lands with one approval commit (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["outcome"].startswith("PR 51 squash-merged"))' "$RUN_DIR/evidence/tc-5102-merge.json"` prints `ok True`)  
**And** the merged plan holds two `approved_by:` lines, the second naming the Decision Record (verify: `git --git-dir "$UAT_ORIGIN" show staging:$PLAN | grep -c approved_by` prints `2`; `git --git-dir "$UAT_ORIGIN" show staging:$PLAN | grep -q "0199a6f0-0510-7000-8000-000000000030"; echo $?` prints `0`)  
**And** the merge head is one commit past the request SHA, the gate's `approved_by:` commit (verify: `git --git-dir "$UAT_ORIGIN" rev-list --count "$PR_SHA"..plan/epic-6` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5102 /tmp/cfuat-37/plan-5102.yaml /tmp/cfuat-37/plan-5102-approved.yaml
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
