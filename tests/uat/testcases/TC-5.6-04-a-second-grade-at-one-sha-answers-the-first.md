# TC-5.6-04: A second grade at one SHA answers the first

Proves Story 5.6 acceptance criterion 6 and the review round's idempotency rule (`epics.md:1593-1594`,
`designs/02-factory-records/grade.pr.md`, `shared/domain/entities/run.py:31`, AD-16, FR-33): the same SHA
always answers the same `grade.pr`, even when `staging` moved between the calls, and no second grade or
state record is written.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 6/6 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The case seeds one
Gold SHA, grades it, moves `staging`, then asks again with a new `request_id`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.6-04: the second call answers the first grade and writes nothing

**Priority**: Critical
**Design Ref**: `designs/02-factory-records/grade.pr.md` "A grade is a fact at a SHA"; `designs/README.md:170`; `shared/domain/rules/pr_grade.py`; FR-33

**Given** a harness home and a Gold-ready Story branch at one SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5604-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5604
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-6-pr-grade origin/staging
mkdir -p "$SCRATCH/src"
printf 'APP = True\n' > "$SCRATCH/src/app.py"
git -C "$SCRATCH" add src/app.py
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: add the app"
git -C "$SCRATCH" push -q origin story/5-6-pr-grade
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "runs/5-6").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-6/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0564-7000-8000-000000000001", "time": "2026-11-05T09:00:00Z",
    "agent": "review-lead", "kind": "run.state-changed",
    "request_id": f"seed:5-6:reviewing:{sha[:12]}", "story_id": "5-6",
    "from": "validating", "to": "reviewing", "lab_id": "lab-1", "sha": sha, "pr": 51,
    "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-6/holdouts.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0564-7000-8000-000000000002", "time": "2026-11-05T08:59:00Z",
    "agent": "lab-1-validator", "kind": "holdout.result",
    "request_id": f"seed:5-6:holdout:{sha[:12]}", "target": "story",
    "scenario_id": "HS-01", "sha": sha, "result": "pass", "story_id": "5-6",
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0564-7000-8000-000000000003", "time": "2026-11-05T08:58:00Z",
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
  > "$RUN_DIR/evidence/tc-5604-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5604-sha.txt"
```  
**Then** the runner deployed and the run ends at `reviewing` (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5604-harness.txt"` prints `1` and `python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readlines()[-1])["to"])' "$FACTORY/runs/5-6/state.jsonl"` prints `reviewing`)  

**When** the Delivery Manager grades, moves `staging`, then grades the same SHA with a new `request_id`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5604-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5604-first.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}", "action": "grade", "story_id": "5-6", "pr": 51, "sha": "$PR_SHA"}
JSON
MOVE=/tmp/cfuat-37/scratch-5604-move
git clone -q "$UAT_ORIGIN" "$MOVE"
git -C "$MOVE" checkout -q staging
mkdir -p "$MOVE/src"
printf 'OTHER = True\n' > "$MOVE/src/other.py"
git -C "$MOVE" add src/other.py
git -C "$MOVE" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: move staging"
git -C "$MOVE" push -q origin staging
celestia request <<JSON > "$RUN_DIR/evidence/tc-5604-second.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}:again", "action": "grade", "story_id": "5-6", "pr": 51, "sha": "$PR_SHA"}
JSON
celestia records tail --record grades --story-id 5-6 --n 5 \
  > "$RUN_DIR/evidence/tc-5604-grades.json" 2>&1
wc -l < "$FACTORY/runs/5-6/state.jsonl" > "$RUN_DIR/evidence/tc-5604-state-lines.txt"
python3 -c 'import json,sys; print(sum(1 for line in open(sys.argv[1]) if json.loads(line)["to"] == "grading"))' \
  "$FACTORY/runs/5-6/state.jsonl" > "$RUN_DIR/evidence/tc-5604-grading-count.txt"
cat "$RUN_DIR/evidence/tc-5604-first.json" "$RUN_DIR/evidence/tc-5604-second.json"
```  
**Then** both calls are accepted with the same outcome (verify: `python3 -c 'import json,sys; a=json.load(open(sys.argv[1]))["data"]; b=json.load(open(sys.argv[2]))["data"]; print(a["state"], b["state"], a["outcome"] == b["outcome"])' "$RUN_DIR/evidence/tc-5604-first.json" "$RUN_DIR/evidence/tc-5604-second.json"` prints `accepted accepted True`)  
**And** `grades.jsonl` still holds one `grade.pr` (verify: `python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["data"]["records"]))' "$RUN_DIR/evidence/tc-5604-grades.json"` prints `1`)  
**And** the state log holds the seed and one `grading` record (verify: `cat "$RUN_DIR/evidence/tc-5604-state-lines.txt"` prints `2` and `cat "$RUN_DIR/evidence/tc-5604-grading-count.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5604 /tmp/cfuat-37/scratch-5604-move
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
