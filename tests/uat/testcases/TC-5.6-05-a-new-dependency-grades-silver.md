# TC-5.6-05: A new dependency grades Silver and a compatible upgrade does not

Proves Story 5.6 acceptance criteria 3 and 4 (and the approved deferred entry) (`epics.md:1584-1588`,
`shared/domain/rules/risk_flags.py`, AD-16, FR-33): an added dependency raises `unplanned-dependency` at
the manifest and grades Silver, while a compatible bump of the same dependency raises nothing and grades
Gold. No record holds the Blueprint's dependency list, so the planned case still raises the flag and the
Delivery Manager answers it in the PR thread.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 6/6 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. Two runs use one
home: the first adds a dependency on a Story branch; the second first puts the dependency at `^1.2.0` on
`staging`, then bumps it to `^1.3.0` on a fresh Story branch.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.6-05 (first part): an added dependency is `unplanned-dependency` and Silver

**Priority**: Critical
**Design Ref**: `shared/domain/rules/risk_flags.py` `dependency_flags`; `epics.md:1587`; FR-33

**Given** a harness home and a Story branch that adds `"left-pad": "^1.3.0"` to `package.json`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5605-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5605
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-6-new-dependency origin/staging
printf '{"name": "shop", "dependencies": {"left-pad": "^1.3.0"}}\n' > "$SCRATCH/package.json"
git -C "$SCRATCH" add package.json
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: add left-pad"
git -C "$SCRATCH" push -q origin story/5-6-new-dependency
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "runs/5-6").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-6/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0565-7000-8000-000000000001", "time": "2026-11-05T09:00:00Z",
    "agent": "review-lead", "kind": "run.state-changed",
    "request_id": f"seed:5-6:reviewing:{sha[:12]}", "story_id": "5-6",
    "from": "validating", "to": "reviewing", "lab_id": "lab-1", "sha": sha, "pr": 51,
    "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-6/holdouts.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0565-7000-8000-000000000002", "time": "2026-11-05T08:59:00Z",
    "agent": "lab-1-validator", "kind": "holdout.result",
    "request_id": f"seed:5-6:holdout:{sha[:12]}", "target": "story",
    "scenario_id": "HS-01", "sha": sha, "result": "pass", "story_id": "5-6",
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0565-7000-8000-000000000003", "time": "2026-11-05T08:58:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:5-6:1",
    "story_id": "5-6", "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-1000", "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-6-new-dependency", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None}
state["checks"] = {sha: [
    {"name": "factory-quality", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
    {"name": "factory-quality/tests", "status": "completed", "conclusion": "success",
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
  > "$RUN_DIR/evidence/tc-5605-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5605-first-sha.txt"
```  
**Then** the runner deployed and the run ends at `reviewing` (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5605-harness.txt"` prints `1` and `python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readlines()[-1])["to"])' "$FACTORY/runs/5-6/state.jsonl"` prints `reviewing`)  

**When** the Delivery Manager grades the branch  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5605-first-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5605-first-grade.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}", "action": "grade", "story_id": "5-6", "pr": 51, "sha": "$PR_SHA"}
JSON
celestia records tail --record grades --story-id 5-6 --n 1 \
  > "$RUN_DIR/evidence/tc-5605-first-grades.json" 2>&1
cat "$RUN_DIR/evidence/tc-5605-first-grade.json"
```  
**Then** the grade is `silver` with `unplanned-dependency` at `package.json` (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1]))["data"]["records"][0]; print(r["grade"], r["failed_checks"]); print(r["risk_flags"])' "$RUN_DIR/evidence/tc-5605-first-grades.json"` prints `silver []` then `[{"flag": "unplanned-dependency", "path": "package.json"}]`)  

### TC-5.6-05 (second part): a compatible bump raises no flag and grades Gold

**Priority**: Critical
**Design Ref**: `shared/domain/rules/risk_flags.py` `_dependencies`; `epics.md:1587`; FR-33

**Given** `package.json` at `^1.2.0` on `staging` and a Story branch that moves it to `^1.3.0`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SEED=/tmp/cfuat-37/scratch-5605-seed
git clone -q "$UAT_ORIGIN" "$SEED"
git -C "$SEED" checkout -q staging
printf '{"name": "shop", "dependencies": {"left-pad": "^1.2.0"}}\n' > "$SEED/package.json"
git -C "$SEED" add package.json
git -C "$SEED" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: seed the dependency"
git -C "$SEED" push -q origin staging
SCRATCH=/tmp/cfuat-37/scratch-5605-bump
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-6-compatible origin/staging
printf '{"name": "shop", "dependencies": {"left-pad": "^1.3.0"}}\n' > "$SCRATCH/package.json"
git -C "$SCRATCH" add package.json
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: bump left-pad"
git -C "$SCRATCH" push -q origin story/5-6-compatible
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "runs/5-6/state.jsonl").open("a", encoding="utf-8").write(json.dumps({
    "id": "0199a6f0-0565-7000-8000-000000000004", "time": "2026-11-05T10:00:00Z",
    "agent": "review-lead", "kind": "run.state-changed",
    "request_id": f"seed:5-6:reviewing:{sha[:12]}", "story_id": "5-6",
    "from": "validating", "to": "reviewing", "lab_id": "lab-1", "sha": sha, "pr": 51,
    "lab_loop": 0, "review_cycle": 0,
}) + "\n")
(factory / "runs/5-6/holdouts.jsonl").open("a", encoding="utf-8").write(json.dumps({
    "id": "0199a6f0-0565-7000-8000-000000000005", "time": "2026-11-05T09:59:00Z",
    "agent": "lab-1-validator", "kind": "holdout.result",
    "request_id": f"seed:5-6:holdout:{sha[:12]}", "target": "story",
    "scenario_id": "HS-01", "sha": sha, "result": "pass", "story_id": "5-6",
}) + "\n")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.write_text(json.dumps({
    "id": "0199a6f0-0565-7000-8000-000000000006", "time": "2026-11-05T09:58:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:5-6:2",
    "story_id": "5-6", "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-1001", "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"].update({"headRefOid": sha, "headRefName": "story/5-6-compatible"})
state["checks"][sha] = state["checks"][next(iter(state["checks"]))]
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
grep -qx "reviews/51/$PR_SHA.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "reviews/51/$PR_SHA.json" >> "$FACTORY_HOME/registry/write-journal.txt"
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5605-second-sha.txt"
git --git-dir "$UAT_ORIGIN" show staging:package.json > "$RUN_DIR/evidence/tc-5605-base-package.json"
git -C "$SCRATCH" show HEAD:package.json > "$RUN_DIR/evidence/tc-5605-head-package.json"
cat "$RUN_DIR/evidence/tc-5605-base-package.json" "$RUN_DIR/evidence/tc-5605-head-package.json"
```  
**Then** the base and the head carry the same name at a compatible version (verify: `grep -c '"left-pad": "\^1.2.0"' "$RUN_DIR/evidence/tc-5605-base-package.json"` prints `1` and `grep -c '"left-pad": "\^1.3.0"' "$RUN_DIR/evidence/tc-5605-head-package.json"` prints `1`)  

**When** the Delivery Manager grades the compatible bump  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5605-second-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5605-second-grade.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}", "action": "grade", "story_id": "5-6", "pr": 51, "sha": "$PR_SHA"}
JSON
celestia records tail --record grades --story-id 5-6 --n 1 \
  > "$RUN_DIR/evidence/tc-5605-second-grades.json" 2>&1
cat "$RUN_DIR/evidence/tc-5605-second-grade.json"
```  
**Then** the grade is `gold` with no flag (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1]))["data"]["records"][0]; print(r["grade"], r["failed_checks"], r["risk_flags"])' "$RUN_DIR/evidence/tc-5605-second-grades.json"` prints `gold [] []`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5605 /tmp/cfuat-37/scratch-5605-seed /tmp/cfuat-37/scratch-5605-bump
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
