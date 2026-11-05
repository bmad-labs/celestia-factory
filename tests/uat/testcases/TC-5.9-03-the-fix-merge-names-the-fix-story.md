# TC-5.9-03: The fix merge names the fix Story that restored the grade

Proves Story 5.9 acceptance criterion 3 (`epics.md:1658-1660`, `02-factory-records/grade.readiness.md`,
D5, FR-32): after a grade dropped, a merge that brings `staging` back up writes one `grade.readiness`
`gold` whose `previous` is `silver` and whose `fix_story_id` is the Story of the `merged` run record for
that PR, and both the drop and the rise read back through `celestia records tail`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in `gh`
answers `commits/<sha>/pulls` from `gh-state.json`'s `commit_pulls` and the SHA's check runs from its
`checks` map. The case pushes a real commit to the stand-in `origin`'s `staging` and seeds the fix
Story's `run.state-changed` `merged` record, because the readiness loop reads it. One tick of the
runner's 60 s loop carries the grade.

**Harness gate**: Control YES — the case drives the real runner's loop, the real `celestia` CLI and a
scratch `git` origin, all on the VM; no desktop click is needed. Observation YES — it reads
`grades/readiness.jsonl` through `celestia records tail` and the CLI's response, never the product's own
report. Verdict: Runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.9-03: a rise carries `fix_story_id` and both records read back

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/grade_readiness_usecase.py` `_last_drop`, `_fix_eligible` and
`_fix_story`; `shared/domain/rules/readiness_grade.py` `restored` and `tier_rank`;
`02-factory-records/grade.readiness.md`; `02-factory-records/run.state-changed.md`; D5; FR-32

**Given** a harness home, a start `gold` grade and a `silver` merge drop on file, and a new `staging` tip whose check run is green and whose Holdout results pass  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5903-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5903
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q staging
B="$SCRATCH/.ai-aftifacts/planning-artifacts"
mkdir -p "$B/intent" "$B/prds" "$B/architecture" "$B/design" "$B/holdouts" \
  "$SCRATCH/.github/workflows" "$SCRATCH/.factory-runtime/config"
printf '# intent\n' > "$B/intent/intent.md"
printf '# prd\n' > "$B/prds/prd.md"
printf '# architecture\n' > "$B/architecture/spine.md"
printf '# design\n' > "$B/design/design.md"
printf 'HS-01\n' > "$B/holdouts/HS-01.md"
printf 'HS-02\n' > "$B/holdouts/HS-02.md"
printf 'name: quality\n' > "$SCRATCH/.github/workflows/ci.yml"
printf '# review the diff\n' > "$SCRATCH/.github/pull_request_template.md"
printf 'app_start_command = "npm run dev"\n' > "$SCRATCH/.factory-runtime/config/factory.toml"
printf 'node_modules\n' > "$SCRATCH/.gitignore"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-9: fix the checkout"
git -C "$SCRATCH" push -q origin staging
TIP=$(git -C "$SCRATCH" rev-parse HEAD)
printf '%s' "$TIP" > "$RUN_DIR/evidence/tc-5903-tip.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" "$TIP" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
factory, state_path, tip = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "grades").mkdir(parents=True, exist_ok=True)
rows = [
    {"id": "0199a6f0-0593-7000-8000-000000000001", "time": "2026-11-05T09:18:00Z",
     "agent": "runner", "kind": "grade.readiness",
     "request_id": "seed:readiness:start:" + tip[:12],
     "sha": tip, "grade": "gold", "trigger": "start", "failed_checks": []},
    {"id": "0199a6f0-0593-7000-8000-000000000002", "time": "2026-11-05T09:20:00Z",
     "agent": "runner", "kind": "grade.readiness",
     "request_id": "seed:readiness:merge:" + "2" * 12,
     "sha": "2" * 40, "grade": "silver", "trigger": "merge",
     "previous": "gold", "merge_pr": 62, "failed_checks": ["holdouts-on-staging"]},
]
(factory / "grades/readiness.jsonl").write_text(
    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
)
# The drop's own notice: a settled drop always puts this item in the DM's inbox, and `_fix_eligible`
# names a fix Story only for a drop whose notice was delivered.
(factory / "agents/delivery-manager").mkdir(parents=True, exist_ok=True)
(factory / "agents/delivery-manager/inbox.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0593-7000-8000-000000000003", "time": "2026-11-05T09:20:30Z",
    "agent": "runner", "kind": "inbox.item",
    "request_id": "runner:readiness-drop:" + "2" * 12,
    "to": "delivery-manager", "item": "notice",
    "ref": "0199a6f0-0593-7000-8000-000000000002",
    "summary": "Readiness dropped from gold to silver after PR 62 merged at 2222222. "
               "Ask the PO for a fix Story at the front of the build order.",
}) + "\n", encoding="utf-8")
moment = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
results = [
    {"id": f"0199a6f0-0593-7000-8000-00000000010{n}", "time": moment, "agent": "lab-1-validator",
     "kind": "holdout.result", "request_id": f"seed:holdout:staging:{scenario}:{tip[:12]}",
     "target": "staging", "scenario_id": scenario, "sha": tip, "result": "pass"}
    for n, scenario in ((1, "HS-01"), (2, "HS-02"))
]
(factory / "grades/staging-holdouts.jsonl").write_text(
    "".join(json.dumps(row) + "\n" for row in results), encoding="utf-8"
)
(factory / "runs/12-7").mkdir(parents=True, exist_ok=True)
(factory / "runs/12-7/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0593-7000-8000-000000000201", "time": "2026-11-05T09:21:00Z",
    "agent": "delivery-manager", "kind": "run.state-changed",
    "request_id": f"seed:12-7:merged:{tip[:12]}", "story_id": "12-7",
    "from": "merging", "to": "merged", "lab_id": "lab-1", "sha": tip, "pr": 63,
    "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
state = json.loads(state_path.read_text(encoding="utf-8"))
state.setdefault("commit_pulls", {})[tip] = [
    {"number": 63, "merged_at": moment, "base": {"ref": "staging"}}
]
state["pr"] = {"number": 63, "url": "https://github.com/acme/uat37/pull/63",
               "headRefOid": tip, "headRefName": "story/12-7", "baseRefName": "staging",
               "state": "MERGED", "mergedAt": moment, "title": "12-7: restore the checkout"}
state.setdefault("checks", {})[tip] = [
    {"name": "factory-quality", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
]
state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", tip)
PY
for path in grades/readiness.jsonl grades/staging-holdouts.jsonl \
  agents/delivery-manager/inbox.jsonl runs/12-7/state.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The records and their journal lines are written while the runner is down; `start-harness.sh`
# kills the running process and starts one that reads the journal from disk, so the seed is not
# a stray change and is not archived.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5903-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5903-session.txt" 2>&1
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5903-harness.txt"` prints `1`)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5903-restart.txt"` prints `1`)  
**And** one `silver` drop is on file (verify: `python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("grade") == "silver"))' "$FACTORY/grades/readiness.jsonl"` prints `1`)  
**And** the DM holds the drop's own notice (verify: `python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("request_id") == "runner:readiness-drop:" + "2" * 12))' "$FACTORY/agents/delivery-manager/inbox.jsonl"` prints `1`)  

**When** one 60 s loop runs on the settled fix tip  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
TIP=$(cat "$RUN_DIR/evidence/tc-5903-tip.txt")
for _ in $(seq 1 40); do
  python3 -c 'import json,sys; tip=sys.argv[2]; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("trigger") == "merge" and json.loads(l).get("sha") == tip))' \
    "$FACTORY/grades/readiness.jsonl" "$TIP" 2>/dev/null | grep -q 1 && break
  sleep 5
done
celestia records tail --record readiness --n 3 > "$RUN_DIR/evidence/tc-5903-readiness.json" 2>&1
python3 - "$RUN_DIR/evidence/tc-5903-readiness.json" > "$RUN_DIR/evidence/tc-5903-fields.txt" 2>&1 <<'PY'
import json, sys
records = json.load(open(sys.argv[1]))["data"]["records"]
print("records", len(records))
for record in records:
    print("trigger", record["trigger"], "grade", record["grade"])
rise = records[-1]
print("previous", rise.get("previous"))
print("merge_pr", rise.get("merge_pr"))
print("fix_story_id", rise.get("fix_story_id"))
print("failed", ",".join(rise["failed_checks"]) or "none")
PY
cat "$RUN_DIR/evidence/tc-5903-fields.txt"
```  
**Then** both the drop and the rise read back with the start grade (verify: `grep -c '^records 3$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1`)  
**And** the log holds a start `gold`, a `silver` drop and a `gold` rise (verify: `grep -c '^trigger start grade gold$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1`, `grep -c '^trigger merge grade silver$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1`, and `grep -c '^trigger merge grade gold$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1`)  
**And** the rise names the last grade and the fix merge (verify: `grep -c '^previous silver$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1` and `grep -c '^merge_pr 63$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1`)  
**And** the rise names the fix Story (verify: `grep -c '^fix_story_id 12-7$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1`)  
**And** no check failed on the rise (verify: `grep -c '^failed none$' "$RUN_DIR/evidence/tc-5903-fields.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5903
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
