# TC-5.8-04: The User's approval merges the Silver PR, and without it nothing merges

Proves Story 5.8 acceptance criterion 3 (`epics.md:1640-1641`, `ARCHITECTURE-SPINE.md:450` AD-16 step 1,
`designs/README.md:176`, `designs/02-factory-records/decision.recorded.md:12`, FR-18, FR-33): a Silver grade at
X merges from `parked` only with a `decision.recorded` of subject `silver-pr` at that PR and SHA, through
Story 5.7's merge path; without that record the request answers `CF401`, names the record it wants, and
writes nothing.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-15/`), 11/11 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. Each Story branch
holds its spec with `status: 'in-review'`, so the `done` commit has a status line to move. The stand-in
`pr merge` records the argv and points `staging` at the merged head rather than making a squash commit.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.8-04: the record approves the merge at the graded SHA

**Priority**: Critical
**Design Ref**: `shared/domain/rules/decision.py` `approves_silver`;
`modules/delivery/usecases/execute_request_usecase.py` `_merge_grade`; `designs/README.md:176`;
`02-factory-records/decision.recorded.md`; AD-16; FR-18

**Given** a harness home, two parked Silver PRs, and no Decision Record for either  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5804-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5804
git clone -q "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
git -C "$SCRATCH" checkout -q -b story/5-8-silver origin/staging
cat > "$SCRATCH/.ai-aftifacts/implementation-artifacts/spec-5-8-silver.md" <<'MD'
---
title: '5.8 Silver PRs wait for the User'
status: 'in-review'
---

## Tasks & Acceptance
MD
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-8: silver"
git -C "$SCRATCH" push -q origin story/5-8-silver
SHA_58=$(git -C "$SCRATCH" rev-parse HEAD)
git -C "$SCRATCH" checkout -q origin/staging
git -C "$SCRATCH" checkout -q -b story/5-9-silver origin/staging
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
cat > "$SCRATCH/.ai-aftifacts/implementation-artifacts/spec-5-9-silver.md" <<'MD'
---
title: '5.9 Readiness Grade after every merge'
status: 'in-review'
---

## Tasks & Acceptance
MD
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-9: silver"
git -C "$SCRATCH" push -q origin story/5-9-silver
SHA_59=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$SHA_58" "$SHA_59" <<'PY'
import json, pathlib, sys
factory, gh_state, sha58, sha59 = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4]
for story, pr, sha in (("5-8", 51, sha58), ("5-9", 52, sha59)):
    (factory / f"runs/{story}").mkdir(parents=True, exist_ok=True)
    (factory / f"runs/{story}/state.jsonl").write_text(json.dumps({
        "id": f"0199a6f0-0584-7000-8000-0000000000{pr}",
        "time": "2026-11-05T09:02:00Z",
        "agent": "delivery-manager", "kind": "run.state-changed",
        "request_id": f"seed:{story}:parked:{sha[:12]}", "story_id": story,
        "from": "grading", "to": "parked", "lab_id": "lab-1", "sha": sha, "pr": pr,
        "lab_loop": 0, "review_cycle": 0,
    }) + "\n", encoding="utf-8")
    (factory / f"runs/{story}/grades.jsonl").write_text(json.dumps({
        "id": f"0199a6f0-0584-7000-8000-0000000001{pr}",
        "time": "2026-11-05T09:01:00Z",
        "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:{pr}:{sha[:12]}",
        "story_id": story, "pr": pr, "sha": sha, "grade": "silver", "failed_checks": [],
        "risk_flags": [{"flag": "always-review", "path": "src/auth/login.py"}],
    }) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha58,
               "headRefName": "story/5-8-silver", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Silver PRs wait for the User"}
state["prs"] = [{"number": 52, "url": "https://github.com/acme/uat37/pull/52", "headRefOid": sha59,
                 "headRefName": "story/5-9-silver", "baseRefName": "staging", "state": "OPEN",
                 "mergedAt": None, "title": "The readiness grade"}]
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded parked silver at", sha58, sha59)
PY
for story in 5-8 5-9; do
  for path in "runs/$story/state.jsonl" "runs/$story/grades.jsonl"; do
    grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
      echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
  done
done
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5804-session.txt" 2>&1
printf '%s' "$SHA_58" > "$RUN_DIR/evidence/tc-5804-sha.txt"
printf '%s' "$SHA_59" > "$RUN_DIR/evidence/tc-5804-sha-59.txt"
cat "$RUN_DIR/evidence/tc-5804-session.txt"
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5804-harness.txt"` prints `1`)  
**And** no Decision Record exists (verify: `grep -c 'silver-pr' "$FACTORY/decisions.jsonl" 2>/dev/null || true` prints nothing or `0`)  

**When** the Delivery Manager records the User's approval and asks for the merge of PR 51  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5804-sha.txt")
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-5804-record.json" 2>&1
{"request_id": "delivery-manager:decision:51:silver", "subject": "silver-pr", "approves": true, "question": "May the runner merge Silver PR 51 at the graded SHA?", "user_words": "yes, the login change is safe", "where": "https://github.com/acme/uat37/pull/51#pullrequestreview-1001", "pr": 51, "sha": "$PR_SHA"}
JSON
celestia request <<JSON > "$RUN_DIR/evidence/tc-5804-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "story_id": "5-8", "pr": 51, "sha": "$PR_SHA"}
JSON
NEW_HEAD=$(python3 -c 'import json,sys; a=json.load(open(sys.argv[1]))["merges"][-1]["argv"]; print(a[a.index("--match-head-commit")+1])' "$UAT_GH_STATE")
python3 - "$UAT_GH_STATE" "$FACTORY" "$NEW_HEAD" > "$RUN_DIR/evidence/tc-5804-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
factory, head = pathlib.Path(sys.argv[2]), sys.argv[3]
check = state["check_runs"][-1]
print("merges", len(state["merges"]))
print("check", check["name"], check["head_sha"] == head, check["output"]["title"])
print("state", [(json.loads(line)["from"], json.loads(line)["to"])
                for line in (factory / "runs/5-8/state.jsonl").read_text().splitlines()])
PY
cat "$RUN_DIR/evidence/tc-5804-record.json" "$RUN_DIR/evidence/tc-5804-merge.json" \
  "$RUN_DIR/evidence/tc-5804-facts.txt"
```  
**Then** the Decision Record landed for PR 51 at the graded SHA (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["kind"], r["subject"], r["pr"], len(r["sha"]))' "$FACTORY/decisions.jsonl"` prints `decision.recorded silver-pr 51 40`)  
**And** the merge is accepted (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"].get("outcome") is not None)' "$RUN_DIR/evidence/tc-5804-merge.json"` prints `ok True`)  
**And** one merge landed (verify: `grep -c '^merges 1$' "$RUN_DIR/evidence/tc-5804-facts.txt"` prints `1`)  
**And** `factory/graded` names the new head and the `silver` grade (verify: `grep -c '^check factory/graded True silver$' "$RUN_DIR/evidence/tc-5804-facts.txt"` prints `1`)  
**And** the run reads `grading parked`, then `parked merging`, then `merging merged` (verify: `grep -c "state \[('grading', 'parked'), ('parked', 'merging'), ('merging', 'merged')\]" "$RUN_DIR/evidence/tc-5804-facts.txt"` prints `1`)  

**When** the Delivery Manager asks to merge PR 52, whose Silver grade has no Decision Record  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-5804-sha-59.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-5804-refused.json" 2>&1
{"request_id": "delivery-manager:request:merge:52:${PR_SHA:0:12}", "action": "merge", "story_id": "5-9", "pr": 52, "sha": "$PR_SHA"}
JSON
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-5804-refused-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
print("merges", len(state["merges"]))
print("check_runs", len(state["check_runs"]))
PY
python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if json.loads(l)["kind"] == "request.refused"]; print(r[-1]["code"]); print(r[-1]["message"])' \
  "$FACTORY/requests.jsonl" > "$RUN_DIR/evidence/tc-5804-refusal-record.txt"
cat "$RUN_DIR/evidence/tc-5804-refused.json" "$RUN_DIR/evidence/tc-5804-refused-facts.txt" \
  "$RUN_DIR/evidence/tc-5804-refusal-record.txt"
```  
**Then** the request is refused with `CF401` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["code"])' "$RUN_DIR/evidence/tc-5804-refused.json"` prints `CF401`)  
**And** the message names the `silver-pr` record (verify: `grep -c 'silver-pr' "$RUN_DIR/evidence/tc-5804-refusal-record.txt"` prints `1`)  
**And** nothing was written on GitHub (verify: `grep -c '^merges 1$' "$RUN_DIR/evidence/tc-5804-refused-facts.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5804
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
