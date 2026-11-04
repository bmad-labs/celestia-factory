# TC-5.6-01: A clean PR grades Gold and the run moves to `grading`

Proves Story 5.6 acceptance criteria 1, 2 and 6 (`epics.md:1577-1594`, `designs/02-factory-records/grade.pr.md`,
AD-16, FR-33): the Delivery Manager asks for a grade at one SHA, the runner reads only results keyed by
that SHA, writes one `grade.pr` with `gold` and two empty arrays, and moves the run `reviewing → grading`.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 8/8 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. One real Story branch on the harness's bare `origin`, one seeded `reviewing` move, one
passing Holdout result, one verdict file and the SHA's green check runs. No real GitHub, keychain, product
repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.6-01: the Gold grade lands and the run enters `grading`

**Priority**: Critical
**Design Ref**: `designs/02-factory-records/grade.pr.md`; `designs/README.md:170` "reviewing → grading";
`shared/domain/rules/pr_grade.py`; `shared/domain/rules/risk_flags.py`; AD-16; FR-33

**Given** a harness home, a Story branch at the PR head, and the run at `reviewing` with green evidence at that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5601-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5601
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
state_file = factory / "runs/5-6/state.jsonl"
state_file.parent.mkdir(parents=True, exist_ok=True)
state_file.write_text(json.dumps({
    "id": "0199a6f0-0560-7000-8000-000000000001",
    "time": "2026-11-05T09:00:00Z",
    "agent": "review-lead",
    "kind": "run.state-changed",
    "request_id": f"seed:5-6:reviewing:{sha[:12]}",
    "story_id": "5-6",
    "from": "validating",
    "to": "reviewing",
    "lab_id": "lab-1",
    "sha": sha,
    "pr": 51,
    "lab_loop": 0,
    "review_cycle": 0,
}) + "\n", encoding="utf-8")
holdouts = factory / "runs/5-6/holdouts.jsonl"
holdouts.write_text(json.dumps({
    "id": "0199a6f0-0560-7000-8000-000000000002",
    "time": "2026-11-05T08:59:00Z",
    "agent": "lab-1-validator",
    "kind": "holdout.result",
    "request_id": f"seed:5-6:holdout:{sha[:12]}",
    "target": "story",
    "scenario_id": "HS-01",
    "sha": sha,
    "result": "pass",
    "story_id": "5-6",
}) + "\n", encoding="utf-8")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0560-7000-8000-000000000003",
    "time": "2026-11-05T08:58:00Z",
    "agent": "review-lead",
    "kind": "review.verdict",
    "request_id": "review-lead:verdict:5-6:1",
    "story_id": "5-6",
    "pr": 51,
    "sha": sha,
    "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-1000",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {
    "number": 51,
    "url": "https://github.com/acme/uat37/pull/51",
    "headRefOid": sha,
    "headRefName": "story/5-6-pr-grade",
    "baseRefName": "staging",
    "state": "OPEN",
    "mergedAt": None,
}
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
  > "$RUN_DIR/evidence/tc-5601-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5601-sha.txt"
cat "$RUN_DIR/evidence/tc-5601-harness.txt" "$RUN_DIR/evidence/tc-5601-session.txt"
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5601-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5601-harness.txt"` prints `1`)  
**And** the run log ends at `reviewing` (verify: `python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readlines()[-1])["to"])' "$FACTORY/runs/5-6/state.jsonl"` prints `reviewing`)  

**When** the Delivery Manager asks for the grade at that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5601-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5601-grade.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${PR_SHA:0:12}", "action": "grade", "story_id": "5-6", "pr": 51, "sha": "$PR_SHA"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-5601-grade-exit.txt"
celestia records tail --record grades --story-id 5-6 --n 1 \
  > "$RUN_DIR/evidence/tc-5601-grades.json" 2>&1
tail -n 1 "$FACTORY/runs/5-6/state.jsonl" > "$RUN_DIR/evidence/tc-5601-state.json"
tail -n 1 "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-5601-inbox.json"
cat "$RUN_DIR/evidence/tc-5601-grade.json" "$RUN_DIR/evidence/tc-5601-grade-exit.txt"
```  
**Then** the request was accepted with exit code `0` (verify: `grep -c '"state": "accepted"' "$RUN_DIR/evidence/tc-5601-grade.json"` prints `1` and `grep -c '^exit=0$' "$RUN_DIR/evidence/tc-5601-grade-exit.txt"` prints `1`)  
**And** `grades.jsonl` holds one `gold` grade with both arrays empty (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1]))["data"]["records"][0]; print(r["grade"], r["failed_checks"], r["risk_flags"], r["sha"] == sys.argv[2])' "$RUN_DIR/evidence/tc-5601-grades.json" "$PR_SHA"` prints `gold [] [] True`)  
**And** the run state is `reviewing → grading` at the graded SHA and PR (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["from"], r["to"], r["sha"] == sys.argv[2], r["pr"])' "$RUN_DIR/evidence/tc-5601-state.json" "$PR_SHA"` prints `reviewing grading True 51`)  
**And** the DM's inbox carries one `request-outcome` item (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["kind"], r["item"])' "$RUN_DIR/evidence/tc-5601-inbox.json"` prints `inbox.item request-outcome`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5601
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
