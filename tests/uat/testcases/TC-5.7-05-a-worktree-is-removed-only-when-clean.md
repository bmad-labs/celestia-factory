# TC-5.7-05: A worktree is removed only when it is clean

Proves Story 5.7 acceptance criterion 5 (`epics.md:1619-1620`, AD-8, FR-12): the merged Story's worktree
is removed when it holds no uncommitted work, and kept when it does. The merge itself is `done` in both
cases.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 10/10 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The first half is
TC-5.7-01's clean worktree; the second half rebuilds the home and seeds the same Story with one uncommitted
file, because a worktree that the first merge removed cannot be re-dirtied.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.7-05: The clean worktree goes, the dirty one stays

**Priority**: High
**Design Ref**: `01-project-structure/shared-domain.md` `GitApi.worktree_remove`; `04-egress-api/git.md:27`;
`06-data-modeling/worktrees.jsonc`; AD-8

**Given** a harness home, a Story at `grading` with a `gold` grade and a clean Story worktree  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5705-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5705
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
    "id": "0199a6f0-0575-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0575-7000-8000-000000000010", "time": "2026-11-05T09:02:30Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-7", "pr": 51, "sha": sha, "grade": "gold", "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-7-merge-proof", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Gold PRs merge to staging"}
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
for path in runs/5-7/state.jsonl runs/5-7/grades.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
git -C "$FACTORY_HOME/work" fetch -q origin
git -C "$FACTORY_HOME/work" worktree add -q "$FACTORY_HOME/work/lab-1/story-5-7" story/5-7-merge-proof
python3 - "$FACTORY" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, sha = pathlib.Path(sys.argv[1]), sys.argv[2]
(factory / "worktrees.json").write_text(json.dumps({
    "updated_at": "2026-11-05T09:02:00Z",
    "worktrees": [{
        "path": "/tmp/cfuat-37/home/work/lab-1/story-5-7", "kind": "story", "owner": "lab-1-dev",
        "lab_id": "lab-1", "story_id": "5-7", "branch": "story/5-7-merge-proof", "head": sha,
        "dirty": False,
    }],
}, indent=2) + "\n", encoding="utf-8")
PY
grep -qx "worktrees.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "worktrees.json" >> "$FACTORY_HOME/registry/write-journal.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5705-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5705-sha.txt"
# The seed is written while the runner is down; the restart re-reads the journal from disk, so neither
# the entry nor the seeded records are stray.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5705-pass-harness.txt" 2>&1
```  
**Then** the runner started again over the seeded home (verify: `grep -q 'socket_exit=0' "$RUN_DIR/evidence/tc-5705-pass-harness.txt"; echo $?` prints `0`)  
**And** the worktree is clean (verify: `git -C "$FACTORY_HOME/work/lab-1/story-5-7" status --porcelain` prints nothing)  
**And** `worktrees.json` names it (verify: `grep -q "story-5-7" "$FACTORY/worktrees.json"; echo $?` prints `0`)  

**When** the Delivery Manager merges the clean Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5705-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5705-clean.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
test -e "$FACTORY_HOME/work/lab-1/story-5-7"; echo "worktree_present=$?" > "$RUN_DIR/evidence/tc-5705-clean-tree.txt"
cat "$RUN_DIR/evidence/tc-5705-clean.json" "$RUN_DIR/evidence/tc-5705-clean-tree.txt"
```  
**Then** the merge is done (verify: `grep -q '"outcome": "PR 51 squash-merged' "$RUN_DIR/evidence/tc-5705-clean.json"; echo $?` prints `0`)  
**And** the clean worktree is gone (verify: `grep -q 'worktree_present=1' "$RUN_DIR/evidence/tc-5705-clean-tree.txt"; echo $?` prints `0`)  

**Given** a fresh home and the same Story with one uncommitted file  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5705-harness-2.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5705-dirty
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
    "id": "0199a6f0-0576-7000-8000-000000000001", "time": "2026-11-05T09:22:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0576-7000-8000-000000000010", "time": "2026-11-05T09:22:30Z",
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
git -C "$FACTORY_HOME/work" fetch -q origin
git -C "$FACTORY_HOME/work" worktree add -q "$FACTORY_HOME/work/lab-1/story-5-7" story/5-7-merge-proof
printf 'HALF = True\n' > "$FACTORY_HOME/work/lab-1/story-5-7/src/half_written.py"
python3 - "$FACTORY" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, sha = pathlib.Path(sys.argv[1]), sys.argv[2]
(factory / "worktrees.json").write_text(json.dumps({
    "updated_at": "2026-11-05T09:22:00Z",
    "worktrees": [{
        "path": "/tmp/cfuat-37/home/work/lab-1/story-5-7", "kind": "story", "owner": "lab-1-dev",
        "lab_id": "lab-1", "story_id": "5-7", "branch": "story/5-7-merge-proof", "head": sha,
        "dirty": False,
    }],
}, indent=2) + "\n", encoding="utf-8")
PY
grep -qx "worktrees.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "worktrees.json" >> "$FACTORY_HOME/registry/write-journal.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5705-session-2.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5705-sha-2.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5705-pass-harness-2.txt" 2>&1
```  
**Then** the seeded entry reads clean while the worktree holds a file, so the flag comes from the refresh and
not from the seed (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([w["dirty"] for w in d["worktrees"] if w["path"].endswith("story-5-7")])' "$FACTORY/worktrees.json"` prints `[False]`)  
**And** the worktree is dirty on disk (verify: `git -C "$FACTORY_HOME/work/lab-1/story-5-7" status --porcelain | grep -q half_written.py; echo $?` prints `0`)  

**When** the Delivery Manager merges the dirty Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5705-sha-2.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5705-dirty.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
test -e "$FACTORY_HOME/work/lab-1/story-5-7"; echo "worktree_present=$?" > "$RUN_DIR/evidence/tc-5705-dirty-tree.txt"
sleep 65
cp "$FACTORY/worktrees.json" "$RUN_DIR/evidence/tc-5705-worktrees.json" 2>/dev/null || true
cat "$RUN_DIR/evidence/tc-5705-dirty.json" "$RUN_DIR/evidence/tc-5705-dirty-tree.txt"
```  
**Then** the merge is done (verify: `grep -q '"outcome": "PR 51 squash-merged' "$RUN_DIR/evidence/tc-5705-dirty.json"; echo $?` prints `0`)  
**And** the dirty worktree stays (verify: `grep -q 'worktree_present=0' "$RUN_DIR/evidence/tc-5705-dirty-tree.txt"; echo $?` prints `0`)  
**And** `worktrees.json` names it `dirty: true` (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([w["dirty"] for w in d["worktrees"] if w["path"].endswith("story-5-7")])' "$RUN_DIR/evidence/tc-5705-worktrees.json"` prints `[True]`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5705 /tmp/cfuat-37/scratch-5705-dirty
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
