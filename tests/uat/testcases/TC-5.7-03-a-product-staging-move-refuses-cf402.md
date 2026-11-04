# TC-5.7-03: `staging` moved by a product file refuses the merge with `CF402`

Proves Story 5.7 acceptance criterion 2's refusal half (`epics.md:1609-1611`, AD-16, FR-12): a move of
`staging` that changed a product file answers `CF402`, nothing merges and nothing is checked, the run
stops at `merging`, and the Delivery Manager's claim back to the Lab is `merging → claimed`, which spends
no Review Cycle.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 6/6 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The seeds are
TC-5.7-01's, plus one `src/late.py` commit on `origin/staging`, and the run carries `review_cycle: 1` so a
spent cycle would be visible.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.7-03: A product move is stale base and costs no Review Cycle

**Priority**: Critical
**Design Ref**: `shared/domain/rules/staging_move.py`; `designs/README.md:178` "merging → claimed"; AD-16;
`01-project-structure/error-codes.md:30`; FR-12

**Given** a harness home, the Story `5-7` at `grading` with one cycle spent, and a product commit on `staging`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5703-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5703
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
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
(factory / "runs/5-7").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-7/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0573-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 1,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0573-7000-8000-000000000010", "time": "2026-11-05T09:02:30Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-7", "pr": 51, "sha": sha, "grade": "gold", "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-7-merge-proof", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Gold PRs merge to staging"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
for path in runs/5-7/state.jsonl runs/5-7/grades.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
MOVED=/tmp/cfuat-37/scratch-5703-moved
git clone -q "$UAT_ORIGIN" "$MOVED"
git -C "$MOVED" checkout -q staging
mkdir -p "$MOVED/src"
printf 'LATE = True\n' > "$MOVED/src/late.py"
git -C "$MOVED" add --all
git -C "$MOVED" -c user.name=UAT -c user.email=uat@example.com commit -q -m "late product change"
git -C "$MOVED" push -q origin staging
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$PLAN"
cat > "$PLAN/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The review loop and the rescue share one design.
    approved_by: 0199a6f0-0560-7000-8000-000000000550
stories:
  - id: 5-7
    unit: epic-5
    title: Gold PRs merge to staging
    kind: feature
    depends_on: []
    touches: ["src/merge/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-7
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5703-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5703-sha.txt"
```  
**Then** the run log ends at `grading` with one cycle spent (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"], r["review_cycle"])' "$FACTORY/runs/5-7/state.jsonl"` prints `grading 1`)  

**When** the Delivery Manager asks for the merge  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5703-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5703-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
tail -n 1 "$FACTORY/runs/5-7/state.jsonl" > "$RUN_DIR/evidence/tc-5703-state.json"
cat "$RUN_DIR/evidence/tc-5703-merge.json" "$RUN_DIR/evidence/tc-5703-state.json"
```  
**Then** the request answers `accepted` with `CF402` (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-5703-merge.json"` prints `accepted CF402`)  
**And** the run stops at `merging` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["to"])' "$RUN_DIR/evidence/tc-5703-state.json"` prints `merging`)  
**And** no merge and no check run was logged (verify: `python3 -c 'import json,sys; s=json.load(open(sys.argv[1])); print(len(s["merges"]), len(s["check_runs"]))' "$UAT_GH_STATE"` prints `0 0`)  

**When** the Delivery Manager claims the Story back after the Lab rebases  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5703-claim.json" 2>&1
{"request_id": "delivery-manager:run:5-7:stale-base:1", "story_id": "5-7", "to": "claimed", "lab_id": "lab-1", "pr": 51}
JSON
tail -n 1 "$FACTORY/runs/5-7/state.jsonl" > "$RUN_DIR/evidence/tc-5703-claim-state.json"
cat "$RUN_DIR/evidence/tc-5703-claim.json" "$RUN_DIR/evidence/tc-5703-claim-state.json"
```  
**Then** the claim landed (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["from"], d["data"]["to"])' "$RUN_DIR/evidence/tc-5703-claim.json"` prints `ok merging claimed`)  
**And** the claim spends no Review Cycle (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["review_cycle"])' "$RUN_DIR/evidence/tc-5703-claim-state.json"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5703 /tmp/cfuat-37/scratch-5703-moved
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
