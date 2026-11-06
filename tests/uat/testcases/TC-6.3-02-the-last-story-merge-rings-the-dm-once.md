# TC-6.3-02: The last Story of a unit merged rings the DM once, and a replay adds nothing

Proves Story 6.3 acceptance criterion 1 (`epics.md` Story 6.3, FR-31, AD-16): when the last Story of a work
unit is merged, the runner writes one retrospective `notice` in the Delivery Manager's inbox, and a replayed
merge request writes no second one. The unit is the plan's first, so the summary says there is no previous
retrospective and the `ref` is the unit's own path.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The seeds are
TC-5.7-04's: a Story branch with its spec, the run at `grading`, one `gold` grade at the head SHA, and the
stand-in `gh` PR state. The gate's `merge/` worktree holds a one-unit plan. No real GitHub, keychain,
product repo, Claude Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner, the real `celestia request` CLI, a scratch
`git` origin and the stand-in `gh` on the VM; no desktop click is needed. Observation YES — it reads
`origin`'s refs, the stand-in `gh` state, the DM's `inbox.jsonl` and the run record, never the product's own
report. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.3-02: one notice on the merge, none on the replay

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/execute_request_usecase.py` `_merge_story`, `_answer_merged`;
`modules/delivery/usecases/announce_retro_usecase.py` `execute`, `_previous`, `_tail`;
`shared/domain/rules/plan_retro.py` `previous_unit`, `retro_document`; AD-16; AD-20; FR-31

**Given** a harness home, the Story `5-7` at `grading` with a `gold` grade, and a one-unit plan  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6302-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6302-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6302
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
mkdir -p "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
cat > "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The plan's first unit.
    approved_by: 0199a6f0-0632-7000-8000-000000000001
stories:
  - id: 5-7
    unit: epic-5
    title: Gold PRs merge to staging
    kind: feature
    depends_on: []
    touches: ["src/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-7
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
(factory / "runs/5-7").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-7/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0632-7000-8000-000000000007", "time": "2026-11-07T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0632-7000-8000-000000000008", "time": "2026-11-07T09:02:30Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-7", "pr": 51, "sha": sha, "base_sha": sha, "grade": "gold",
    "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-7-merge-proof", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Gold PRs merge to staging"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in runs/5-7/state.jsonl runs/5-7/grades.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6302-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6302-dm-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6302-sha.txt"
cat "$RUN_DIR/evidence/tc-6302-restart.txt" "$RUN_DIR/evidence/tc-6302-dm-session.txt"
```  
**Then** the runner restarted over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6302-restart.txt"` prints `1`)  
**And** the DM inbox holds no notice before the merge (verify: `test ! -s "$FACTORY/agents/delivery-manager/inbox.jsonl"; echo $?` prints `0`)  

**When** the Delivery Manager asks for the merge of the unit's last Story  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6302-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6302-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:6302", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
sleep 10
cat "$RUN_DIR/evidence/tc-6302-merge.json"
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-6302-facts.txt" <<'PY'
import json, re, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in
        (factory / "agents/delivery-manager/inbox.jsonl").read_text(encoding="utf-8").splitlines()]
items = [row for row in rows if row.get("kind") == "inbox.item" and row.get("item") == "notice"]
print("items", len(items))
for item in items:
    print("id", bool(re.fullmatch(r"runner:retro:epic-5:5-7:merged", item["request_id"])))
    print("summary", item["summary"])
    print("ref", item["ref"])
PY
cat "$RUN_DIR/evidence/tc-6302-facts.txt"
```  
**Then** the request is accepted and one merge lands (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["data"]["outcome"])' "$RUN_DIR/evidence/tc-6302-merge.json" | grep -qx "PR 51 squash-merged to staging at $(cut -c1-12 "$RUN_DIR/evidence/tc-6302-sha.txt")"; echo $?` prints `0`)  
**And** the DM holds exactly one retrospective `notice` (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6302-facts.txt"` prints `1`)  
**And** the item is keyed by the unit, the Story and its ending (verify: `grep -c '^id True$' "$RUN_DIR/evidence/tc-6302-facts.txt"` prints `1`)  
**And** the summary names the merge, the `-H 5` target and the missing previous retrospective (verify: `grep -c '^summary The last Story of epic-5 is merged; run `bmad-retrospective -H 5`, with no previous retrospective\.$' "$RUN_DIR/evidence/tc-6302-facts.txt"` prints `1`)  
**And** the ref is the unit's own path in the Blueprint (verify: `grep -c '^ref .ai-aftifacts/planning-artifacts/epics\.md$' "$RUN_DIR/evidence/tc-6302-facts.txt"` prints `1`)  

**When** the Delivery Manager asks again at the same SHA with a new request id  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6302-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6302-replay.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:replay", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
sleep 5
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-6302-replay-facts.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in
        (factory / "agents/delivery-manager/inbox.jsonl").read_text(encoding="utf-8").splitlines()]
print("items", len([row for row in rows if row.get("item") == "notice"]))
PY
cat "$RUN_DIR/evidence/tc-6302-replay.json" "$RUN_DIR/evidence/tc-6302-replay-facts.txt"
```  
**Then** the replay answers that the PR was already merged (verify: `grep -c '"outcome": "PR 51 was already merged"' "$RUN_DIR/evidence/tc-6302-replay.json"` prints `1`)  
**And** the DM still holds one retrospective `notice` (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6302-replay-facts.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6302
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
