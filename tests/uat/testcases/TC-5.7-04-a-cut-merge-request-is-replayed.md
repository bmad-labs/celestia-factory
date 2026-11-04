# TC-5.7-04: A cut merge request is replayed by the loop and merges once

Proves Story 5.7 acceptance criterion 4 (`epics.md:1613-1614`, AD-16, FR-12): a `request.submitted` record
with no `request.done` or `request.refused` is replayed by the next loop, merges once, and writes no second
commit on the PR branch.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 5/5 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The seeds are
TC-5.7-01's, plus one `request.submitted` merge record that no outcome names, written straight into
`requests.jsonl` as a crash between the record and the work would leave it.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.7-04: The loop merges once for a cut request

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md:152` "ReconcileRunsUseCase replays"; AD-16 idempotency;
`shared/domain/constants/requests.py`; FR-12

**Given** a harness home, the Story `5-7` at `grading` with a `gold` grade, and one cut `merge` request  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5704-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5704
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
cat > "$RECORDS/sprint-status.yaml" <<'YAML'
last_updated: 11-05-2026 12:10
development_status:
  epic-5: in-progress
  5-7-merge-proof: in-review
  5-8-silver-prs: backlog
YAML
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
    "id": "0199a6f0-0574-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0574-7000-8000-000000000010", "time": "2026-11-05T09:02:30Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-7", "pr": 51, "sha": sha, "grade": "gold", "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
request_id = f"delivery-manager:request:merge:51:{sha[:12]}"
(factory / "requests.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0574-7000-8000-000000000020", "time": "2026-11-05T09:03:00Z",
    "agent": "delivery-manager", "kind": "request.submitted", "request_id": request_id,
    "action": "merge", "story_id": "5-7", "pr": 51, "sha": sha,
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-7-merge-proof", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Gold PRs merge to staging"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print(request_id)
PY
for path in runs/5-7/state.jsonl runs/5-7/grades.jsonl requests.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5704-sha.txt"
# The records and their journal lines are written while the runner is down; `start-harness.sh` kills the
# old process and starts one that reads the journal from disk, so the seed is not a stray.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5704-pass-harness.txt" 2>&1
```  
**Then** the runner started again over the seeded home (verify: `grep -q 'socket_exit=0' "$RUN_DIR/evidence/tc-5704-pass-harness.txt"; echo $?` prints `0`)  
**And** `requests.jsonl` holds one submitted merge and no outcome (verify: `python3 -c 'import json,sys; kinds=[json.loads(l)["kind"] for l in open(sys.argv[1])]; print(kinds)' "$FACTORY/requests.jsonl"` prints `['request.submitted']`)  

**When** one 60 s loop runs  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5704-sha.txt")
for _ in $(seq 1 90); do
  python3 -c 'import json,sys; print(any(json.loads(l)["kind"] == "request.done" for l in open(sys.argv[1])))' \
    "$FACTORY/requests.jsonl" | grep -q True && break
  sleep 2
done
cp "$FACTORY/requests.jsonl" "$RUN_DIR/evidence/tc-5704-requests.jsonl"
git --git-dir "$UAT_ORIGIN" rev-list --count "$PR_SHA..refs/heads/story/5-7-merge-proof" \
  > "$RUN_DIR/evidence/tc-5704-commits.txt" 2>&1
python3 -c 'import json,sys; s=json.load(open(sys.argv[1])); print(len(s["merges"]), len(s["check_runs"]))' \
  "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-5704-calls.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5704-requests.jsonl" "$RUN_DIR/evidence/tc-5704-commits.txt" \
  "$RUN_DIR/evidence/tc-5704-calls.txt"
```  
**Then** one `request.done` names the cut record (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])]; d=[x for x in r if x["kind"]=="request.done"]; print(len(d), d[0]["request_ref"] == [x for x in r if x["kind"]=="request.submitted"][0]["id"])' "$RUN_DIR/evidence/tc-5704-requests.jsonl"` prints `1 True`)  
**And** one merge ran (verify: `cat "$RUN_DIR/evidence/tc-5704-calls.txt"` prints `1 1`)  
**And** the PR branch holds one new commit (verify: `cat "$RUN_DIR/evidence/tc-5704-commits.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5704
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
