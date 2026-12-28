# TC-pq-02: The grade is a label on the PR

Proves the spec's row "Grade moves" (`spec-pr-questions-on-the-pr.md`, FR-33): the PR holds one grade label, and the next
grade replaces it. A label GitHub refuses never blocks the grade.

**Status**: PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`)

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its
scratch home `/tmp/cfuat-37/home`. `fake-gh.py` keeps the PR's comments, labels and assignees in `$UAT_GH_STATE`.
`always_review = ["src/auth/**"]` makes a change of `src/auth/login.py` Silver.

**Harness gate**: Control YES: the case calls the real `celestia request` against the real runner. Observation YES: the
result is read from the stand-in GitHub state and the record files, not from the command's answer.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-pq-02: one label, the last grade

**Priority**: High
**Design Ref**: `shared/api/impl/github_gh_api.py` `set_grade_label`; `04-egress-api/github.md` "Set the grade label"; FR-33

**Given** a harness home and a PR graded Silver  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-pq02-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" > "$RUN_DIR/evidence/tc-pq02-session.txt" 2>&1
grade() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$1" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$1"}
JSON
}
SHA=$("$HARNESS/seed-silver.sh" auth 'LOCKED = True')
grade "$SHA" > "$RUN_DIR/evidence/tc-pq02-grade-1.json" 2>&1
python3 -c 'import json,sys; print([l for l in json.load(open(sys.argv[1]))["pr_labels"].get("51", []) if l in ("gold", "silver", "bronze")])' "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-pq02-first.txt"
```  
**Then** the only grade label of the PR is `silver` (verify: `cat "$RUN_DIR/evidence/tc-pq02-first.txt"` prints `['silver']`)  

**When** the next commit leaves the "always review" path and the PR is graded again  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
grade() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$1" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$1"}
JSON
}
SHA=$("$HARNESS/seed-silver.sh" plain 'NAME = "shop"')
grade "$SHA" > "$RUN_DIR/evidence/tc-pq02-grade-2.json" 2>&1
celestia records tail --record grades --story-id 5-8 --n 1 > "$RUN_DIR/evidence/tc-pq02-grades-2.json" 2>&1
python3 -c 'import json,sys; print([l for l in json.load(open(sys.argv[1]))["pr_labels"].get("51", []) if l in ("gold", "silver", "bronze")])' "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-pq02-second.txt"
```  
**Then** the grade is `gold` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["records"][0]["grade"])' "$RUN_DIR/evidence/tc-pq02-grades-2.json"` prints `gold`)  
**And** the PR holds the label `gold` alone (verify: `cat "$RUN_DIR/evidence/tc-pq02-second.txt"` prints `['gold']`)  

**When** GitHub refuses the label at the next grade  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
grade() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$1" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$1"}
JSON
}
SHA=$("$HARNESS/seed-silver.sh" auth 'LOCKED = "again"')
python3 - "$UAT_GH_STATE" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["failures"] = [{"match": ["label", "create", "gold"], "message": "HTTP 403: Resource not accessible by integration"}]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
grade "$SHA" > "$RUN_DIR/evidence/tc-pq02-grade-3.json" 2>&1
celestia records tail --record grades --story-id 5-8 --n 1 > "$RUN_DIR/evidence/tc-pq02-grades-3.json" 2>&1
python3 -c 'import json,sys; s=json.load(open(sys.argv[1])); print(s["pr_labels"].get("51"), len(s["failures"]))' "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-pq02-third.txt"
```  
**Then** the grade still stands as `silver` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["records"][0]["grade"])' "$RUN_DIR/evidence/tc-pq02-grades-3.json"` prints `silver`)  
**And** the refusal was used and the old label stays (verify: `cat "$RUN_DIR/evidence/tc-pq02-third.txt"` prints `['gold'] 0`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
