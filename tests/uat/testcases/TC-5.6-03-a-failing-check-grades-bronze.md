# TC-5.6-03: A failing check grades Bronze and the claim spends one Review Cycle

Proves Story 5.6 acceptance criteria 5 and 6 (`epics.md:1590-1594`, `designs/README.md:173`,
`shared/domain/entities/run.py:46`, AD-16, FR-8, FR-33): a failing check makes the grade `bronze`,
`failed_checks` names it, and the Delivery Manager's next claim moves `grading → claimed` and spends one
Review Cycle.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 5/5 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The case seeds the
four moves before the review and the plan entry the claim reads, because they are the precondition.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.6-03: Bronze names the check and the next claim spends a cycle

**Priority**: Critical
**Design Ref**: `designs/02-factory-records/grade.pr.md`; `designs/README.md:173` "grading → claimed";
`shared/domain/rules/pr_grade.py`; `shared/domain/entities/run.py:46`; FR-8; FR-33

**Given** a harness home, the Story `5-6` in the plan, and its run at `reviewing` with one failing check  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5603-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The review loop and the rescue share one design.
    approved_by: 0199a6f0-0560-7000-8000-000000000550
stories:
  - id: 5-6
    unit: epic-5
    title: PR Grade before any merge
    kind: feature
    depends_on: []
    touches: ["src/grade/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-6
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
SCRATCH=/tmp/cfuat-37/scratch-5603
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-6-pr-grade origin/staging
mkdir -p "$SCRATCH/src/grade"
printf 'GRADE = True\n' > "$SCRATCH/src/grade/app.py"
git -C "$SCRATCH" add src/grade/app.py
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: add the grade"
git -C "$SCRATCH" push -q origin story/5-6-pr-grade
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
STAGING_SHA=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" "$STAGING_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha, staging = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]),
                                   sys.argv[3], sys.argv[4])
(factory / "runs/5-6").mkdir(parents=True, exist_ok=True)
rows = [
    (None, "claimed", "delivery-manager", {"lab_id": "lab-1", "sha": staging}),
    ("claimed", "building", "lab-1-dev", {}),
    ("building", "validating", "lab-1-validator", {"lab_id": "lab-1", "sha": sha}),
    ("validating", "reviewing", "review-lead", {"lab_id": "lab-1", "sha": sha}),
]
lines = []
for index, (before, after, agent, extra) in enumerate(rows):
    lines.append(json.dumps({
        "id": f"0199a6f0-0563-7000-8000-00000000000{index}", "time": f"2026-11-05T09:0{index}:00Z",
        "agent": agent, "kind": "run.state-changed", "request_id": f"seed:5-6:{after}",
        "story_id": "5-6", "from": before, "to": after, "lab_loop": 0, "review_cycle": 1, **extra,
    }) + "\n")
(factory / "runs/5-6/state.jsonl").write_text("".join(lines), encoding="utf-8")
(factory / "runs/5-6/holdouts.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0563-7000-8000-000000000010", "time": "2026-11-05T08:59:00Z",
    "agent": "lab-1-validator", "kind": "holdout.result",
    "request_id": f"seed:5-6:holdout:{sha[:12]}", "target": "story",
    "scenario_id": "HS-01", "sha": sha, "result": "pass", "story_id": "5-6",
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0563-7000-8000-000000000011", "time": "2026-11-05T08:58:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:5-6:1",
    "story_id": "5-6", "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-1000", "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-6-pr-grade", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None}
state["checks"] = {sha: [
    {"name": "factory-quality", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
    {"name": "factory-quality/tests", "status": "completed", "conclusion": "failure",
     "app": {"slug": "celestia-factory"}},
    {"name": "quality-weakened", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
]}
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in runs/5-6/state.jsonl runs/5-6/holdouts.jsonl "reviews/51/$PR_SHA.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5603-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5603-sha.txt"
```  
**Then** the run log ends at `reviewing` with one cycle spent (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"], r["review_cycle"])' "$FACTORY/runs/5-6/state.jsonl"` prints `reviewing 1`)  

**When** the Delivery Manager asks for the grade  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5603-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5603-grade.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}", "action": "grade", "story_id": "5-6", "pr": 51, "sha": "$PR_SHA"}
JSON
celestia records tail --record grades --story-id 5-6 --n 1 \
  > "$RUN_DIR/evidence/tc-5603-grades.json" 2>&1
tail -n 1 "$FACTORY/runs/5-6/state.jsonl" > "$RUN_DIR/evidence/tc-5603-state.json"
cat "$RUN_DIR/evidence/tc-5603-grade.json"
```  
**Then** the grade is `bronze` and names the failing check (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1]))["data"]["records"][0]; print(r["grade"], r["failed_checks"], r["risk_flags"])' "$RUN_DIR/evidence/tc-5603-grades.json"` prints `bronze ["factory-quality/tests"] []`)  
**And** the run state is `grading` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["to"])' "$RUN_DIR/evidence/tc-5603-state.json"` prints `grading`)  

**When** the Delivery Manager claims the Story back  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5603-claim.json" 2>&1
{"request_id": "delivery-manager:run:5-6:grade:1", "story_id": "5-6", "to": "claimed", "lab_id": "lab-1", "pr": 51}
JSON
tail -n 1 "$FACTORY/runs/5-6/state.jsonl" > "$RUN_DIR/evidence/tc-5603-claim-state.json"
cat "$RUN_DIR/evidence/tc-5603-claim.json"
```  
**Then** the claim landed (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["from"], d["data"]["to"])' "$RUN_DIR/evidence/tc-5603-claim.json"` prints `ok grading claimed`)  
**And** the move is `grading → claimed` and spends the second Review Cycle (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["from"], r["to"], r["review_cycle"], r["lab_loop"])' "$RUN_DIR/evidence/tc-5603-claim-state.json"` prints `grading claimed 2 0`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5603
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
