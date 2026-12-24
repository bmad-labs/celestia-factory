# TC-5.8-01: A Silver grade asks the User on the PR with the code quoted

Proves Story 5.8 acceptance criterion 1 (`epics.md:1630-1635`, `04-egress-api/github.md:33`,
`designs/README.md:174`, AD-16, FR-17, FR-33, FR-12): a Silver grade at X makes the runner ask the
`silver-review` Escalation as one comment on the PR. The comment holds the `always-review` flag with its path and the
added line of that path quoted from `base..X`, and does not name the grade. The PR is assigned to the User and holds
the label `silver`. No issue opens. A second `grade` at the same SHA posts no second comment.

**Status**: PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The harness ships
`always_review = ["src/auth/**"]` in the deployed `factory.toml`, so the case changes `src/auth/login.py`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.8-01: one comment holds the question, the flag and the quoted code

**Priority**: Critical
**Design Ref**: `shared/domain/rules/silver_review.py` `escalation_context` and `quoted`;
`shared/domain/rules/github_writes.py` `ask_once`; `04-egress-api/github.md` "One question comment per place"; AD-16's
marker; FR-17, FR-33

**Given** a harness home and a Story branch that changes `src/auth/login.py`, with green evidence at the SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5801-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5801
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-8-silver origin/staging
mkdir -p "$SCRATCH/src/auth"
printf 'LOCKED = True\n' > "$SCRATCH/src/auth/login.py"
git -C "$SCRATCH" add src/auth/login.py
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-8: lock the account"
git -C "$SCRATCH" push -q origin story/5-8-silver
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "runs/5-8").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-8/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0581-7000-8000-000000000001", "time": "2026-11-05T09:00:00Z",
    "agent": "review-lead", "kind": "run.state-changed",
    "request_id": f"seed:5-8:reviewing:{sha[:12]}", "story_id": "5-8",
    "from": "validating", "to": "reviewing", "lab_id": "lab-1", "sha": sha, "pr": 51,
    "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-8/holdouts.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0581-7000-8000-000000000002", "time": "2026-11-05T08:59:00Z",
    "agent": "lab-1-validator", "kind": "holdout.result",
    "request_id": f"seed:5-8:holdout:{sha[:12]}", "target": "story",
    "scenario_id": "HS-01", "sha": sha, "result": "pass", "story_id": "5-8",
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0581-7000-8000-000000000003", "time": "2026-11-05T08:58:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:5-8:1",
    "story_id": "5-8", "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-1000", "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-8-silver", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Silver PRs wait for the User"}
state["comments"] = {}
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
for record_path in runs/5-8/state.jsonl runs/5-8/holdouts.jsonl "reviews/51/$PR_SHA.json"; do
  grep -qx "$record_path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$record_path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5801-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5801-sha.txt"
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5801-harness.txt"` prints `1`)  
**And** the PR holds no comment yet (verify: `python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["comments"].get("51", [])))' "$UAT_GH_STATE"` prints `0`)  

**When** the Delivery Manager asks for the grade  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5801-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5801-grade.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$PR_SHA"}
JSON
celestia records tail --record grades --story-id 5-8 --n 1 \
  > "$RUN_DIR/evidence/tc-5801-grades.json" 2>&1
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-5801-comments.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
comments = state["comments"].get("51", [])
print("comments", len(comments))
for comment in comments:
    print("author", comment.get("author", {}).get("login"))
    print(comment.get("body", ""))
print("assignees", state["pr_assignees"].get("51", []))
print("labels", state["pr_labels"].get("51", []))
print("issues", len(state["issues"]))
PY
cat "$RUN_DIR/evidence/tc-5801-grade.json" "$RUN_DIR/evidence/tc-5801-comments.txt"
```  
**Then** the grade is `silver` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["records"][0]["grade"])' "$RUN_DIR/evidence/tc-5801-grades.json"` prints `silver`)  
**And** the PR holds exactly one comment (verify: `grep -c '^comments 1$' "$RUN_DIR/evidence/tc-5801-comments.txt"` prints `1`)  
**And** the comment asks the question and does not name the grade (verify: `grep -c 'May the Factory merge pull request #51?' "$RUN_DIR/evidence/tc-5801-comments.txt"` prints `1` and `grep -v '^labels ' "$RUN_DIR/evidence/tc-5801-comments.txt" | grep -ci 'silver'` prints `0`)  
**And** the PR is assigned to the User, holds only the label `silver`, and no issue opened (verify: `grep -c "^assignees \['octocat'\]$" "$RUN_DIR/evidence/tc-5801-comments.txt"`, `grep -c "^labels \['silver'\]$" "$RUN_DIR/evidence/tc-5801-comments.txt"` and `grep -c '^issues 0$' "$RUN_DIR/evidence/tc-5801-comments.txt"` each print `1`)  
**And** one numbered line names the path and says in plain words why it needs a look (verify: `grep -c '^1\. .src/auth/login.py.: you asked to see every change of this file$' "$RUN_DIR/evidence/tc-5801-comments.txt"` prints `1`)  
**And** the added line is quoted inside a diff fence (verify: `grep -c '^+LOCKED = True$' "$RUN_DIR/evidence/tc-5801-comments.txt"` prints `1`)  
**And** the comment carries the AD-16 marker and its key (verify: `grep -c 'factory-agent=runner; question=true; key=comment:pr-51:' "$RUN_DIR/evidence/tc-5801-comments.txt"` prints `1`)  

**When** the Delivery Manager asks for the grade again at the same SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5801-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5801-grade-again.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}:again", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$PR_SHA"}
JSON
python3 -c 'import json,sys; print("comments", len(json.load(open(sys.argv[1]))["comments"].get("51", [])))' \
  "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-5801-comments-again.txt"
cat "$RUN_DIR/evidence/tc-5801-grade-again.json" "$RUN_DIR/evidence/tc-5801-comments-again.txt"
```  
**Then** the second request is accepted (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-5801-grade-again.json"` prints `ok`)  
**And** the PR still holds one comment (verify: `cat "$RUN_DIR/evidence/tc-5801-comments-again.txt"` prints `comments 1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5801
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
