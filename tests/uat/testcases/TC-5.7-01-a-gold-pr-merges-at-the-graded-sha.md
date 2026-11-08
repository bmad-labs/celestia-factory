# TC-5.7-01: A Gold PR merges at the graded SHA with its status commit

Proves Story 5.7 acceptance criteria 1 and 3 (`epics.md:1602-1607`, AD-16, `designs/README.md:175-178`,
FR-12, FR-30): a Gold grade at X lets one `merge` request land one status-only commit on X, post
`factory/graded` on the new head, squash-merge with the subject `<Story id>: <PR title> (#<n>)`, move the
run `grading → merging → merged`, and remove the clean worktree.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 9/9 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The case seeds a
real Story branch on the stand-in origin, the run at `grading`, the `grade.pr` at that SHA, the plan entry
the board reads, and a clean Story worktree.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.7-01: The Gold merge lands at the new head

**Priority**: Critical
**Design Ref**: `designs/07-sequences/03-grade-and-merge.puml:66-108`; `designs/README.md:175-178`;
`04-egress-api/github.md:30,38,68`; `shared/domain/rules/done_commit.py`; AD-16; FR-12; FR-30

**Given** a harness home, the Story `5-7` at `grading`, a `gold` `grade.pr` at the PR head, and a clean Story worktree  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5701-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5701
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
BASE_SHA=$(git -C "$SCRATCH" rev-parse origin/staging)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" "$BASE_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
sha, base_sha = sys.argv[3], sys.argv[4]
(factory / "runs/5-7").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-7/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0571-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0571-7000-8000-000000000010", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-7", "pr": 51, "sha": sha, "base_sha": base_sha, "grade": "gold",
    "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-7-merge-proof", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Gold PRs merge to staging"}
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in runs/5-7/state.jsonl runs/5-7/grades.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
git -C "$FACTORY_HOME/work" fetch -q origin
git -C "$FACTORY_HOME/work" worktree add -q "$FACTORY_HOME/work/lab-1/story-5-7" story/5-7-merge-proof
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5701-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5701-sha.txt"
```  
**Then** the run log ends at `grading` (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"])' "$FACTORY/runs/5-7/state.jsonl"` prints `grading`)  
**And** the Story worktree exists and is clean (verify: `git -C "$FACTORY_HOME/work/lab-1/story-5-7" status --porcelain` prints nothing)  

**When** the Delivery Manager asks for the merge  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5701-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5701-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
NEW_HEAD=$(python3 -c 'import json,sys; a=json.load(open(sys.argv[1]))["merges"][-1]["argv"]; print(a[a.index("--match-head-commit")+1])' "$UAT_GH_STATE")
printf '%s' "$NEW_HEAD" > "$RUN_DIR/evidence/tc-5701-new-head.txt"
python3 - "$UAT_GH_STATE" "$FACTORY" > "$RUN_DIR/evidence/tc-5701-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
factory = pathlib.Path(sys.argv[2])
merge = state["merges"][-1]
check = state["check_runs"][-1]
print("merges", len(state["merges"]), "checks", len(state["check_runs"]))
print("argv", merge["argv"])
print("check", check["name"], check["head_sha"], check["external_id"], check["output"]["title"])
print("state", [(json.loads(line)["from"], json.loads(line)["to"])
                for line in (factory / "runs/5-7/state.jsonl").read_text().splitlines()])
PY
cat "$RUN_DIR/evidence/tc-5701-merge.json" "$RUN_DIR/evidence/tc-5701-facts.txt"
```  
**Then** the request is accepted and the merge landed (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"].get("outcome"))' "$RUN_DIR/evidence/tc-5701-merge.json"` prints `ok PR 51 squash-merged to staging at <sha12>`)  
**And** the merge argv names `--squash`, the new head and the subject (verify: `python3 -c 'import json,sys; a=json.load(open(sys.argv[1]))["merges"][-1]["argv"]; print("--squash" in a, "--match-head-commit" in a, a[a.index("--subject")+1])' "$UAT_GH_STATE"` prints `True True 5-7: Gold PRs merge to staging (#51)`)  
**And** `factory/graded` names the new head and the merge's key (verify: `grep -q "^check factory/graded $NEW_HEAD merge:51:$NEW_HEAD gold$" "$RUN_DIR/evidence/tc-5701-facts.txt"; echo $?` prints `0`)  
**And** the commit changes only the two status lines (verify: `git --git-dir "$UAT_ORIGIN" show --unified=0 --format= "$NEW_HEAD" | grep -E '^[+-](status:|  5-7-)'` lists exactly `status: 'done'` and `  5-7-merge-proof: done`)  
**And** the run reads `reviewing grading`, `grading merging` then `merging merged` (verify: `grep -q "state \[('reviewing', 'grading'), ('grading', 'merging'), ('merging', 'merged')\]" "$RUN_DIR/evidence/tc-5701-facts.txt"; echo $?` prints `0`)  
**And** the clean worktree is gone (verify: `test ! -e "$FACTORY_HOME/work/lab-1/story-5-7"; echo $?` prints `0`)  
**And** the DM's inbox holds one `request-outcome` item (verify: `echo '{}' | celestia inbox > "$RUN_DIR/evidence/tc-5701-inbox.json" 2>&1; python3 -c 'import json,sys; items=json.load(open(sys.argv[1]))["data"]["items"]; print(sum(1 for item in items if item["item"] == "request-outcome"))' "$RUN_DIR/evidence/tc-5701-inbox.json"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5701
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
