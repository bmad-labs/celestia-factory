# TC-5.6-02: A path in `always_review` grades Silver and names it

Proves Story 5.6 acceptance criterion 3 (`epics.md:1584-1585`, `designs/02-factory-records/grade.pr.md`,
`designs/01-project-structure/configuration.md:15`, AD-16, AD-18, FR-33): every Gold check passes, one
changed path matches `always_review`, and the grade is `silver` with a flag that names that path.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 4/4 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The harness ships
`always_review = ["src/auth/**"]` in the deployed `factory.toml`, so the case changes `src/auth/login.py`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.6-02: the guarded path raises the flag and the grade is Silver

**Priority**: Critical
**Design Ref**: `designs/01-project-structure/configuration.md:15` `always_review`;
`shared/domain/rules/risk_flags.py` `always_review_flags`; `designs/README.md:171`; FR-33

**Given** a harness home and a Story branch that changes `src/auth/login.py`, with green evidence at the SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5602-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5602
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-6-pr-grade origin/staging
mkdir -p "$SCRATCH/src/auth"
printf 'LOCKED = True\n' > "$SCRATCH/src/auth/login.py"
git -C "$SCRATCH" add src/auth/login.py
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: lock the account"
git -C "$SCRATCH" push -q origin story/5-6-pr-grade
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "runs/5-6").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-6/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0562-7000-8000-000000000001", "time": "2026-11-05T09:00:00Z",
    "agent": "review-lead", "kind": "run.state-changed",
    "request_id": f"seed:5-6:reviewing:{sha[:12]}", "story_id": "5-6",
    "from": "validating", "to": "reviewing", "lab_id": "lab-1", "sha": sha, "pr": 51,
    "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-6/holdouts.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0562-7000-8000-000000000002", "time": "2026-11-05T08:59:00Z",
    "agent": "lab-1-validator", "kind": "holdout.result",
    "request_id": f"seed:5-6:holdout:{sha[:12]}", "target": "story",
    "scenario_id": "HS-01", "sha": sha, "result": "pass", "story_id": "5-6",
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0562-7000-8000-000000000003", "time": "2026-11-05T08:58:00Z",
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
  > "$RUN_DIR/evidence/tc-5602-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5602-sha.txt"
grep -n 'always_review' "$FACTORY_HOME/config/factory.toml" > "$RUN_DIR/evidence/tc-5602-config.txt"
cat "$RUN_DIR/evidence/tc-5602-config.txt"
```  
**Then** the deployed config guards `src/auth/**` (verify: `grep -c 'always_review = \["src/auth/\*\*"\]' "$RUN_DIR/evidence/tc-5602-config.txt"` prints `1`)  
**And** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5602-harness.txt"` prints `1`)  

**When** the Delivery Manager asks for the grade  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5602-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5602-grade.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}", "action": "grade", "story_id": "5-6", "pr": 51, "sha": "$PR_SHA"}
JSON
celestia records tail --record grades --story-id 5-6 --n 1 \
  > "$RUN_DIR/evidence/tc-5602-grades.json" 2>&1
tail -n 1 "$FACTORY/runs/5-6/state.jsonl" > "$RUN_DIR/evidence/tc-5602-state.json"
cat "$RUN_DIR/evidence/tc-5602-grade.json"
```  
**Then** the grade is `silver` and names `always-review` at `src/auth/login.py` (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1]))["data"]["records"][0]; print(r["grade"], r["failed_checks"]); print(r["risk_flags"])' "$RUN_DIR/evidence/tc-5602-grades.json"` prints `silver []` then `[{"flag": "always-review", "path": "src/auth/login.py"}]`)  
**And** the run state is `grading` (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["from"], r["to"])' "$RUN_DIR/evidence/tc-5602-state.json"` prints `reviewing grading`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5602
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
