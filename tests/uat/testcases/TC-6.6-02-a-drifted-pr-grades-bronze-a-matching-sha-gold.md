# TC-6.6-02: A PR on a drifted Story grades Bronze `stale-blueprint`, a matching SHA grades Gold

Proves Story 6.6 acceptance criterion 2 (`epics.md:1787-1788`, AD-16, AD-19, FR-26, FR-33): the grade
compares the Story's recorded `blueprint_refs` hashes with the sections at `origin/staging`. A recorded
hash that no longer matches makes the PR Bronze with `stale-blueprint`; a Story whose recorded hash does
match grades Gold. The drift is read at grade time and never stored as a risk flag, so the Bronze carries
no Silver flag.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in
`origin`'s `staging` holds the Blueprint document and one plan with two Stories: `6-6` records a hash
that differs from the document, `6-7` records the document's real section hash. Each Story has its own
branch, PR and green evidence in the stand-in `gh`. No real GitHub, keychain, product repo, Claude Code
turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner and the real `celestia request grade`.
Observation YES — it reads the `grade.pr` record the runner wrote and the `stale-blueprint` cause in it.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.6-02: the drifted Story is Bronze, the matching Story is Gold

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/execute_request_usecase.py` `_drifted`, `_grade_base`;
`shared/domain/rules/blueprint_drift.py` `section_hashes`, `blueprint_drift`;
`shared/domain/rules/pr_grade.py` `STALE_BLUEPRINT`, `_failed`;
`02-factory-records/grade.pr.md`; `designs/01-project-structure/shared-domain.md:67` (the section hash);
AD-16; AD-19; FR-33

**Given** a harness home, a Blueprint document and a plan whose two Stories record one stale and one matching hash  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6602-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6602-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
DOC=".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-6602
rm -rf "$SCRATCH"
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q staging
mkdir -p "$SCRATCH/.ai-aftifacts/planning-artifacts/prds/prd-shop" \
  "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '## Story 6-6\n\nA Story records the hash of every section it implements.\n' > "$SCRATCH/$DOC"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "blueprint: the section 6-6 implements"
git -C "$SCRATCH" push -q origin staging
TRUE_HASH=$(PYTHONPATH="$PROJECT_ROOT/runtime" python3 - "$SCRATCH/$DOC" <<'PY'
import sys
from celestia.shared.domain.rules.blueprint_section import section_hash
print(section_hash(open(sys.argv[1], encoding="utf-8").read(), "story-6-6"))
PY
)
echo "$TRUE_HASH" > "$RUN_DIR/evidence/tc-6602-true-hash.txt"
cat > "$SCRATCH/$PLAN" <<YAML
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature spans both Stories.
    approved_by: 0199a6f0-0662-7000-8000-000000000662
stories:
  - id: 6-6
    unit: epic-6
    title: Blueprint changes flag the Stories they affect
    kind: feature
    depends_on: []
    touches:
      - src/drift/**
    blueprint_refs:
      - doc: $DOC
        anchor: story-6-6
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  - id: 6-7
    unit: epic-6
    title: A Story whose recorded hash still matches
    kind: feature
    depends_on: []
    touches:
      - src/drift/**
    blueprint_refs:
      - doc: $DOC
        anchor: story-6-6
        sha256: $TRUE_HASH
YAML
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: 6-6 stale, 6-7 matching"
git -C "$SCRATCH" push -q origin staging
git -C "$SCRATCH" checkout -q -b story/6-6-drift staging
mkdir -p "$SCRATCH/src/drift"
printf 'DRIFT = True\n' > "$SCRATCH/src/drift/one.py"
git -C "$SCRATCH" add src/drift/one.py
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "6-6: read the section"
git -C "$SCRATCH" push -q origin story/6-6-drift
SHA1=$(git -C "$SCRATCH" rev-parse HEAD)
git -C "$SCRATCH" checkout -q -b story/6-7-match staging
mkdir -p "$SCRATCH/src/drift"
printf 'MATCH = True\n' > "$SCRATCH/src/drift/two.py"
git -C "$SCRATCH" add src/drift/two.py
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "6-7: the same section"
git -C "$SCRATCH" push -q origin story/6-7-match
SHA2=$(git -C "$SCRATCH" rev-parse HEAD)
printf '%s\n%s\n' "$SHA1" "$SHA2" > "$RUN_DIR/evidence/tc-6602-shas.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" "$SHA1" "$SHA2" <<'PY'
import json, pathlib, sys
factory, gh_state, sha1, sha2 = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]),
                                 sys.argv[3], sys.argv[4])
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha1,
               "headRefName": "story/6-6-drift", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "6-6: read the section"}
for sha in (sha1, sha2):
    state["checks"][sha] = [
        {"name": "factory-quality", "status": "completed", "conclusion": "success",
         "app": {"slug": "celestia-factory"}},
        {"name": "factory-quality/tests", "status": "completed", "conclusion": "success",
         "app": {"slug": "celestia-factory"}},
        {"name": "quality-weakened", "status": "completed", "conclusion": "success",
         "app": {"slug": "celestia-factory"}},
    ]
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
for story, pr, sha, name in (("6-6", 51, sha1, "story-6-6-drift"), ("6-7", 52, sha2, "story-6-7-match")):
    (factory / f"runs/{story}").mkdir(parents=True, exist_ok=True)
    (factory / f"runs/{story}/state.jsonl").write_text(json.dumps({
        "id": f"0199a6f0-0662-7000-8000-00000000{pr:04d}", "time": "2026-11-06T09:00:00Z",
        "agent": "review-lead", "kind": "run.state-changed",
        "request_id": f"seed:{story}:reviewing:{sha[:12]}", "story_id": story,
        "from": "validating", "to": "reviewing", "lab_id": "lab-1", "sha": sha, "pr": pr,
        "lab_loop": 0, "review_cycle": 0,
    }) + "\n", encoding="utf-8")
    (factory / f"runs/{story}/holdouts.jsonl").write_text(json.dumps({
        "id": f"0199a6f0-0662-7000-8000-00000001{pr:04d}", "time": "2026-11-06T08:59:00Z",
        "agent": "lab-1-validator", "kind": "holdout.result",
        "request_id": f"seed:{story}:holdout:{sha[:12]}", "target": "story",
        "scenario_id": "HS-01", "sha": sha, "result": "pass", "story_id": story,
    }) + "\n", encoding="utf-8")
    verdict = factory / f"reviews/{pr}" / f"{sha}.json"
    verdict.parent.mkdir(parents=True, exist_ok=True)
    verdict.write_text(json.dumps({
        "id": f"0199a6f0-0662-7000-8000-00000002{pr:04d}", "time": "2026-11-06T08:58:00Z",
        "agent": "review-lead", "kind": "review.verdict",
        "request_id": f"review-lead:verdict:{story}:1", "story_id": story, "pr": pr, "sha": sha,
        "verdict": "approve",
        "review_url": f"https://github.com/acme/uat37/pull/{pr}#pullrequestreview-6602",
        "findings": [],
    }, indent=2) + "\n", encoding="utf-8")
print("seeded", sha1, sha2)
PY
for path in runs/6-6/state.jsonl runs/6-6/holdouts.jsonl "reviews/51/$SHA1.json" \
  runs/6-7/state.jsonl runs/6-7/holdouts.jsonl "reviews/52/$SHA2.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6602-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6602-session.txt" 2>&1
git -C "$FACTORY_HOME/gate/merge" fetch -q origin 2>/dev/null || true
cat "$RUN_DIR/evidence/tc-6602-shas.txt" "$RUN_DIR/evidence/tc-6602-true-hash.txt"
```  
**Then** the two Stories' branches each change one file off `staging` (verify: `git --git-dir "$UAT_ORIGIN" diff --name-only staging story/6-6-drift` prints `src/drift/one.py` and the same for `story/6-7-match` prints `src/drift/two.py`)  
**And** the plan at `staging` holds one stale hash and one matching hash (verify: `git --git-dir "$UAT_ORIGIN" show staging:.ai-aftifacts/implementation-artifacts/factory-plan.yaml | grep -c 'sha256: aaaa'` prints `1` and `git --git-dir "$UAT_ORIGIN" show staging:.ai-aftifacts/implementation-artifacts/factory-plan.yaml | grep -c "sha256: $(cat "$RUN_DIR/evidence/tc-6602-true-hash.txt")"` prints `1`)  
**And** the runner restarted over the journalled seed (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6602-restart.txt"` prints `1`)  

**When** the Delivery Manager grades PR 51, whose Story recorded a hash that no longer matches  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
SHA1=$(sed -n '1p' "$RUN_DIR/evidence/tc-6602-shas.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6602-grade-1.json" 2>&1
{"request_id": "delivery-manager:request:grade:51:${SHA1:0:12}", "action": "grade", "story_id": "6-6", "pr": 51, "sha": "$SHA1"}
JSON
celestia records tail --record grades --story-id 6-6 --n 1 > "$RUN_DIR/evidence/tc-6602-grades-1.json" 2>&1
python3 - "$RUN_DIR/evidence/tc-6602-grades-1.json" > "$RUN_DIR/evidence/tc-6602-facts-1.txt" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))["data"]["records"][0]
print("grade", record["grade"])
print("failed", record["failed_checks"])
print("flags", record["risk_flags"])
PY
cat "$RUN_DIR/evidence/tc-6602-grade-1.json" "$RUN_DIR/evidence/tc-6602-facts-1.txt"
```  
**Then** the grade is `bronze` (verify: `grep -c '^grade bronze$' "$RUN_DIR/evidence/tc-6602-facts-1.txt"` prints `1`)  
**And** the only Bronze cause is `stale-blueprint` (verify: `grep -c "^failed \['stale-blueprint'\]$" "$RUN_DIR/evidence/tc-6602-facts-1.txt"` prints `1`)  
**And** the Bronze carries no Silver flag (verify: `grep -c '^flags \[\]$' "$RUN_DIR/evidence/tc-6602-facts-1.txt"` prints `1`)  

**When** the Delivery Manager grades PR 52, whose Story recorded the matching hash  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
SHA2=$(sed -n '2p' "$RUN_DIR/evidence/tc-6602-shas.txt")
python3 - "$UAT_GH_STATE" "$SHA2" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 52, "url": "https://github.com/acme/uat37/pull/52", "headRefOid": sys.argv[2],
               "headRefName": "story/6-7-match", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "6-7: the same section"}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
celestia request <<JSON > "$RUN_DIR/evidence/tc-6602-grade-2.json" 2>&1
{"request_id": "delivery-manager:request:grade:52:${SHA2:0:12}", "action": "grade", "story_id": "6-7", "pr": 52, "sha": "$SHA2"}
JSON
celestia records tail --record grades --story-id 6-7 --n 1 > "$RUN_DIR/evidence/tc-6602-grades-2.json" 2>&1
python3 - "$RUN_DIR/evidence/tc-6602-grades-2.json" > "$RUN_DIR/evidence/tc-6602-facts-2.txt" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))["data"]["records"][0]
print("grade", record["grade"])
print("failed", record["failed_checks"])
PY
cat "$RUN_DIR/evidence/tc-6602-grade-2.json" "$RUN_DIR/evidence/tc-6602-facts-2.txt"
```  
**Then** the grade is `gold` (verify: `grep -c '^grade gold$' "$RUN_DIR/evidence/tc-6602-facts-2.txt"` prints `1`)  
**And** no Bronze cause names the Blueprint (verify: `grep -c '^failed \[\]$' "$RUN_DIR/evidence/tc-6602-facts-2.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6602
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
