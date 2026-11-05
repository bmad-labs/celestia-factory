# TC-5.8-02: The DM parks the Silver Story and the Lab takes the next one

Proves Story 5.8 acceptance criterion 1's park half (`epics.md:1630-1635`, `designs/README.md:174`, AD-11,
AD-20, FR-8): a Silver grade leaves the run at `grading`, the Delivery Manager parks it with one
`grading → parked` move that spends no Review Cycle, and the Story's worktree reads `parked: true`. Its
second half is a regression check that a park does not stall the Lab: the next ready Story is claimed in
the same loop (AD-20, Story 4.10), which no Story 5.8 criterion states.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-15/`), 9/9 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The case seeds the
run at `grading`, the `silver` `grade.pr` and the Story's worktree entry, then drives the real
`celestia run set` twice.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.8-02: the park holds both counters and the Lab moves on

**Priority**: Critical
**Design Ref**: `designs/README.md:174` "grading → parked"; `modules/story/usecases/set_run_state_usecase.py`
`_park`; `modules/delivery/usecases/park_story_usecase.py`; AD-11, AD-20; FR-8

**Given** a harness home, the plan with Stories `5-8` and `5-9`, the Story `5-8` at `grading` with a Silver grade, and its worktree entry  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5802-harness.txt" 2>&1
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
    reason: The review loop and the grade share one design.
    approved_by: 0199a6f0-0580-7000-8000-000000000580
stories:
  - id: 5-8
    unit: epic-5
    title: Silver PRs wait for the User
    kind: feature
    depends_on: []
    touches: ["src/auth/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-8
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 5-9
    unit: epic-5
    title: Readiness Grade after every merge
    kind: feature
    depends_on: []
    touches: ["src/quality/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-9
        sha256: 8e1b0a6d3c5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e1f3a5b7c9d1e3f5a7b
YAML
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
WORKTREE="$FACTORY_HOME/work/lab-1/story-5-8"
git clone --quiet "$UAT_ORIGIN" "$WORKTREE"
git -C "$WORKTREE" switch --quiet -c story/5-8-silver
HEAD_SHA=$(git -C "$WORKTREE" rev-parse HEAD)
python3 - "$FACTORY" "$PR_SHA" "$WORKTREE" "$HEAD_SHA" <<'PY'
import json, pathlib, sys
factory, pr_sha, worktree, head = pathlib.Path(sys.argv[1]), *sys.argv[2:]
(factory / "runs/5-8").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-8/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0582-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{pr_sha[:12]}",
    "story_id": "5-8", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": pr_sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-8/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0582-7000-8000-000000000002", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{pr_sha[:12]}",
    "story_id": "5-8", "pr": 51, "sha": pr_sha, "grade": "silver", "failed_checks": [],
    "risk_flags": [{"flag": "always-review", "path": "src/auth/login.py"}],
}) + "\n", encoding="utf-8")
(factory / "worktrees.json").write_text(json.dumps({
    "updated_at": "2026-11-05T09:02:00Z",
    "worktrees": [{
        "path": worktree, "kind": "story", "owner": "lab-1-dev", "lab_id": "lab-1",
        "story_id": "5-8", "branch": "story/5-8-silver", "head": head, "dirty": False,
    }],
}), encoding="utf-8")
print("seeded grading at", pr_sha)
PY
for path in runs/5-8/state.jsonl runs/5-8/grades.jsonl worktrees.json; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5802-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5802-session.txt"
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5802-harness.txt"` prints `1`)  
**And** the run log ends at `grading` (verify: `python3 -c 'import json,sys; print([json.loads(line)["to"] for line in open(sys.argv[1])][-1])' "$FACTORY/runs/5-8/state.jsonl"` prints `grading`)  

**When** the Delivery Manager parks the Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5802-park.json" 2>&1
{"request_id": "delivery-manager:run:5-8:parked:silver", "story_id": "5-8", "to": "parked", "lab_id": "lab-1", "pr": 51, "reason": "Silver Escalation 51 waits for the User"}
JSON
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-5802-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in (factory / "runs/5-8/state.jsonl").read_text().splitlines()]
print("moves", [(row["from"], row["to"]) for row in rows])
print("review_cycle", rows[-1]["review_cycle"], "lab_loop", rows[-1]["lab_loop"])
worktrees = json.loads((factory / "worktrees.json").read_text(encoding="utf-8"))["worktrees"]
print("parked", [entry.get("parked") for entry in worktrees if entry["story_id"] == "5-8"])
PY
cat "$RUN_DIR/evidence/tc-5802-park.json" "$RUN_DIR/evidence/tc-5802-facts.txt"
```  
**Then** the park is accepted (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-5802-park.json"` prints `ok`)  
**And** the last move is `grading parked` (verify: `grep -c "moves \[('reviewing', 'grading'), ('grading', 'parked')\]" "$RUN_DIR/evidence/tc-5802-facts.txt"` prints `1`)  
**And** no Review Cycle was spent (verify: `grep -c 'review_cycle 0 lab_loop 0' "$RUN_DIR/evidence/tc-5802-facts.txt"` prints `1`)  
**And** the worktree reads `parked: true` (verify: `grep -c 'parked \[True\]' "$RUN_DIR/evidence/tc-5802-facts.txt"` prints `1`)  

**When** the Delivery Manager claims Story `5-9`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5802-claim.json" 2>&1
{"request_id": "delivery-manager:run:5-9:claimed:1", "story_id": "5-9", "to": "claimed", "lab_id": "lab-1"}
JSON
for _ in $(seq 1 20); do
  python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(any(s["agent_id"]=="lab-1-dev" for s in (json.loads(p.read_text())["sessions"] if p.exists() else [])))' \
    "$FACTORY_HOME/registry/sessions.json" | grep -q True && break
  sleep 3
done
python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); d=json.loads(p.read_text()) if p.exists() else {"sessions": []}; print([s["story_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-5802-dev-story.txt"
cat "$RUN_DIR/evidence/tc-5802-claim.json" "$RUN_DIR/evidence/tc-5802-dev-story.txt"
```  
**Then** the claim is accepted (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-5802-claim.json"` prints `ok`)  
**And** a Dev Agent session names Story `5-9` (verify: `grep -c "\['5-9'\]" "$RUN_DIR/evidence/tc-5802-dev-story.txt"` prints `1`)  
**And** the parked worktree still sits on its branch (verify: `git -C "$FACTORY_HOME/work/lab-1/story-5-8" branch --show-current` prints `story/5-8-silver`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t lab-1-dev 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
