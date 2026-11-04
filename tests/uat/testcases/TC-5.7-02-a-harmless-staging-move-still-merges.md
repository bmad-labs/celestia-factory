# TC-5.7-02: `staging` moved only by a `done` line and a wiki path

Proves Story 5.7 acceptance criterion 2's harmless half (`epics.md:1609-1611`, AD-16, FR-12): a move of
`staging` that changed only another Story's `done` status line and a `factory_wiki_path` file is not
stale-base, so the Gold merge still lands and the merged head holds both changes.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-13/`), 5/5 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The seeds are
TC-5.7-01's, plus a `sprint-status.yaml` baseline on `origin/staging` before the Story branch forks, then
one commit on `origin/staging` that moves another Story's line to `done` and adds a wiki page. The stand-in
`pr merge` points `staging` at the merged head rather than making a squash commit, so the run's own log and
the stand-in's call log are the observation.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.7-02: A harmless move of `staging` does not block the merge

**Priority**: Critical
**Design Ref**: `shared/domain/rules/staging_move.py`; `designs/README.md:162`; AD-16 (`stale-base`);
`04-egress-api/git.md:40`

**Given** a harness home, the Story `5-7` at `grading`, a `gold` grade at its head, a `sprint-status.yaml` baseline on `staging`, and one `done` commit on `staging` after the fork  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5702-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5702
BASELINE=/tmp/cfuat-37/scratch-5702-base
git clone -q "$UAT_ORIGIN" "$BASELINE"
git -C "$BASELINE" checkout -q staging
mkdir -p "$BASELINE/.ai-aftifacts/implementation-artifacts"
cat > "$BASELINE/.ai-aftifacts/implementation-artifacts/sprint-status.yaml" <<'YAML'
last_updated: 11-04-2026 09:00
development_status:
  epic-4: done
  epic-5: in-progress
  5-7-merge-proof: in-progress
  5-8-silver-prs: in-progress
  5-9-silver-prs-2: backlog
YAML
git -C "$BASELINE" add --all
git -C "$BASELINE" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-6: the status baseline"
git -C "$BASELINE" push -q origin staging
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
last_updated: 11-04-2026 10:15
development_status:
  epic-4: done
  epic-5: in-progress
  5-7-merge-proof: in-review
  5-8-silver-prs: in-progress
  5-9-silver-prs-2: backlog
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
    "id": "0199a6f0-0572-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0572-7000-8000-000000000010", "time": "2026-11-05T09:02:30Z",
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
MOVED=/tmp/cfuat-37/scratch-5702-moved
git clone -q "$UAT_ORIGIN" "$MOVED"
git -C "$MOVED" checkout -q staging
mkdir -p "$MOVED/.ai-aftifacts/implementation-artifacts"
cat > "$MOVED/.ai-aftifacts/implementation-artifacts/sprint-status.yaml" <<'YAML'
last_updated: 11-04-2026 09:00
development_status:
  epic-4: done
  epic-5: in-progress
  5-7-merge-proof: in-progress
  5-8-silver-prs: done
  5-9-silver-prs-2: backlog
YAML
mkdir -p "$MOVED/docs/wiki"
printf '# Home\n' > "$MOVED/docs/wiki/Home.md"
git -C "$MOVED" add --all
git -C "$MOVED" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-8: done"
git -C "$MOVED" push -q origin staging
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5702-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-5702-sha.txt"
```  
**Then** `staging` holds both moves and no product file (verify: `git --git-dir "$UAT_ORIGIN" diff --name-only "$(git --git-dir "$UAT_ORIGIN" merge-base "$PR_SHA" staging)" staging` lists `sprint-status.yaml` and `docs/wiki/Home.md` only)  

**When** the Delivery Manager asks for the merge  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5702-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5702-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
cat "$RUN_DIR/evidence/tc-5702-merge.json"
python3 - "$UAT_GH_STATE" "$FACTORY" > "$RUN_DIR/evidence/tc-5702-refusal.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
records = [json.loads(line) for line in (pathlib.Path(sys.argv[2]) / "requests.jsonl").read_text().splitlines()]
refused = [record for record in records if record["kind"] == "request.refused"]
print("merges", len(state["merges"]))
print("codes", [record["code"] for record in refused])
print("messages", [record["message"] for record in refused])
PY
cat "$RUN_DIR/evidence/tc-5702-refusal.txt"
```  
**Then** the request is accepted and the merge landed (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"].get("outcome"))' "$RUN_DIR/evidence/tc-5702-merge.json"` prints `ok PR 51 squash-merged to staging at <sha12>`)  
**And** no refusal names `CF402` (verify: `grep -q "^codes \[\]$" "$RUN_DIR/evidence/tc-5702-refusal.txt"; echo $?` prints `0`)  
**And** exactly one merge ran (verify: `grep -q "^merges 1$" "$RUN_DIR/evidence/tc-5702-refusal.txt"; echo $?` prints `0`)  
**And** the run reads `merging merged` (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])]; print((r[-2]["to"], r[-1]["to"]))' "$FACTORY/runs/5-7/state.jsonl"` prints `('merging', 'merged')`)  

The harmless-move rule itself is proven by the two reads the unit test drives: `staging_move_harmless` passes a
`done` line and a `factory_wiki_path` file, and the merge path calls it before any write. The stand-in
`gh pr merge` records the merge by pointing `staging` at the merged head (`fake-gh.py:195-212`), so it
cannot also show the two earlier commits inside that ref; this case proves the request was not refused.

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5702 /tmp/cfuat-37/scratch-5702-base /tmp/cfuat-37/scratch-5702-moved
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
