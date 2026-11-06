# TC-6.3-03: The Retro PR merges on the verdict and carries the three outputs only

Proves Story 6.3 acceptance criterion 2 (`epics.md` Story 6.3, FR-31, AD-16, AD-23): a Retro PR from a
`retro/<slug>` branch merges on the Review Lead's `approve` verdict at the head SHA, with no Decision
Record, no grade and no `approved_by` commit, and a path outside the three retrospective outputs answers
`CF412`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds the
plan, `retro/epic-6` adds one retrospective document, and the stand-in `gh` names the PR. No real GitHub,
keychain, product repo, Claude Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner, the real `celestia request` CLI, a scratch
`git` origin and the stand-in `gh` on the VM; no desktop click is needed. Observation YES — it reads the
stand-in `gh` merge and check-run state, `origin`'s `staging` tree, `requests.jsonl` and the decisions log,
never the product's own report. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.3-03: the Retro PR merges on the verdict

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/execute_request_usecase.py` `_merge_plan`, `_merge_retro`,
`_check_retro_pr`, `_check_retro_paths`; `shared/domain/rules/retro_pr_only.py`;
`shared/domain/constants/branches.py` `RETRO_BRANCH_PREFIX`; AD-16; AD-23; FR-31

**Given** a harness home, a `retro/epic-6` branch with the retrospective and its unit's retro key in `sprint-status.yaml`, and its `approve` verdict  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6303-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6303-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6303
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b retro/epic-6 origin/staging
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 6 retrospective\n\n## Findings\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
printf 'last_updated: 11-07-2026 10:00\ndevelopment_status:\n  epic-6-retrospective: done\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective"
git -C "$SCRATCH" push -q origin retro/epic-6
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0633-7000-8000-000000000001", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6303",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6303",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "retro/epic-6", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Epic 6 retrospective"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in "reviews/51/$PR_SHA.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6303-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6303-dm-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6303-sha.txt"
cat "$RUN_DIR/evidence/tc-6303-restart.txt"
```  
**Then** the runner restarted over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6303-restart.txt"` prints `1`)  

**When** the Delivery Manager asks for the merge of the Retro PR  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6303-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6303-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:retro", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6303-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
merge = state["merges"][-1]
check = state["check_runs"][-1]
print("merges", len(state["merges"]))
print("check", check["name"], check["external_id"], check["output"]["title"])
print("head", merge["argv"][merge["argv"].index("--match-head-commit") + 1])
PY
cat "$RUN_DIR/evidence/tc-6303-merge.json" "$RUN_DIR/evidence/tc-6303-facts.txt"
```  
**Then** the request is accepted and one merge lands (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["outcome"])' "$RUN_DIR/evidence/tc-6303-merge.json"` prints `ok PR 51 squash-merged to staging with the epic-6 retrospective reviewed by the Review Lead`)  
**And** the merge is at the request SHA, so no approval commit was pushed (verify: `grep -qx "head $PR_SHA" "$RUN_DIR/evidence/tc-6303-facts.txt"; echo $?` prints `0`)  
**And** `factory/graded` names the retrospective as reviewed (verify: `grep -c '^check factory/graded merge:51:' "$RUN_DIR/evidence/tc-6303-facts.txt"` prints `1` and `grep -q 'epic-6 retrospective$' "$RUN_DIR/evidence/tc-6303-facts.txt"; echo $?` prints `0`)  
**And** exactly one merge ran (verify: `grep -c '^merges 1$' "$RUN_DIR/evidence/tc-6303-facts.txt"` prints `1`)  
**And** the merged `staging` holds the retrospective (verify: `git --git-dir "$UAT_ORIGIN" cat-file -e "staging:.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"; echo $?` prints `0`)  
**And** no Decision Record was written (verify: `test ! -s "$FACTORY/decisions.jsonl"; echo $?` prints `0`)  

**When** the Delivery Manager asks for a Retro PR that also changes product code  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6303b
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b retro/epic-6-code origin/staging
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts" "$SCRATCH/src"
printf '# Epic 6 retrospective\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
printf 'FIX = True\n' > "$SCRATCH/src/fix.py"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective with a fix"
git -C "$SCRATCH" push -q origin retro/epic-6-code
BAD_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$BAD_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/52" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0633-7000-8000-000000000002", "time": "2026-11-07T09:40:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:52:6303",
    "pr": 52, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/52#pullrequestreview-6303",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 52, "url": "https://github.com/acme/uat37/pull/52", "headRefOid": sha,
               "headRefName": "retro/epic-6-code", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Epic 6 retrospective with a fix"}
state["merges"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
for path in "reviews/52/$BAD_SHA.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
celestia request <<JSON > "$RUN_DIR/evidence/tc-6303-bad.json" 2>&1
{"request_id": "delivery-manager:request:merge:52:${BAD_SHA:0:12}:retro", "action": "merge", "pr": 52, "sha": "$BAD_SHA", "work_unit": "epic-6"}
JSON
sleep 5
printf '%s' "$BAD_SHA" > "$RUN_DIR/evidence/tc-6303-bad-sha.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6303-bad-facts.txt" <<'PY'
import json, pathlib, sys
factory, gh_state = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = [json.loads(line) for line in (factory / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
refused = [row for row in rows if row.get("kind") == "request.refused"][-1]
print("code", refused["code"])
print("names", "src/fix.py" in refused["message"])
print("merges", len(json.loads(gh_state.read_text(encoding="utf-8"))["merges"]))
PY
cat "$RUN_DIR/evidence/tc-6303-bad.json" "$RUN_DIR/evidence/tc-6303-bad-facts.txt"
```  
**Then** the request answers `CF412` (verify: `grep -c '"code": "CF412"' "$RUN_DIR/evidence/tc-6303-bad.json"` prints `1`)  
**And** the refusal names the product path (verify: `grep -c '^names True$' "$RUN_DIR/evidence/tc-6303-bad-facts.txt"` prints `1`)  
**And** nothing merged (verify: `grep -c '^merges 0$' "$RUN_DIR/evidence/tc-6303-bad-facts.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6303 /tmp/cfuat-37/scratch-6303b
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
