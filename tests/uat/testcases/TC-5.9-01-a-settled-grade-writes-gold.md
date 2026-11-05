# TC-5.9-01: A settled `staging` tip writes one Gold grade

Proves Story 5.9 acceptance criterion 2 (`epics.md:1654-1656`, `02-factory-records/grade.readiness.md`,
`04-egress-api/github.md`, D1 to D3, FR-32): the `delivery` loop fetches `origin/staging`, and while the
check runs at that SHA are still running and no `staging` Holdout result exists it writes no record; once
both inputs are complete at the same SHA it writes one `grade.readiness` `gold` with `previous`, `merge_pr`
and no failed check.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in `gh`
answers `commits/<sha>/pulls` from `gh-state.json`'s `commit_pulls` and the SHA's check runs from its
`checks` map. The case pushes a real commit to the stand-in `origin`'s `staging`, so the loop's fetch,
reset and tree reads all see it. One tick of the runner's 60 s loop carries the grade.

**Harness gate**: Control YES — the case drives the real runner's loop, the real `celestia` CLI and a
scratch `git` origin, all on the VM; no desktop click is needed. Observation YES — it reads
`grades/readiness.jsonl`, the stand-in `gh` call log and the CLI's response, never the product's own
report. Verdict: Runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.9-01: the loop waits for both inputs, then writes Gold once

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/grade_readiness_usecase.py` `execute_loop` and `_answers`;
`shared/domain/rules/staging_readiness.py` `checks_settled`, `holdouts_pass` and `unsettled_reason`;
`shared/domain/rules/readiness_grade.py` `readiness_grade`; `02-factory-records/grade.readiness.md`;
D1, D2, D3; FR-32

**Given** a harness home, a start grade of `silver` on file, and a new `staging` tip whose tree is Gold-ready but whose check run is still running  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5901-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5901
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
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-9: make staging Gold-ready"
git -C "$SCRATCH" push -q origin staging
TIP=$(git -C "$SCRATCH" rev-parse HEAD)
printf '%s' "$TIP" > "$RUN_DIR/evidence/tc-5901-tip.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" "$TIP" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
factory, state_path, tip = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "grades").mkdir(parents=True, exist_ok=True)
(factory / "grades/readiness.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0590-7000-8000-000000000001", "time": "2026-11-05T09:00:00Z",
    "agent": "runner", "kind": "grade.readiness",
    "request_id": "seed:readiness:start:" + tip[:12],
    "sha": tip, "grade": "silver", "trigger": "start",
    "failed_checks": ["ci-green", "holdouts-on-staging"],
}) + "\n", encoding="utf-8")
state = json.loads(state_path.read_text(encoding="utf-8"))
merged = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
state.setdefault("commit_pulls", {})[tip] = [
    {"number": 61, "merged_at": merged, "base": {"ref": "staging"}}
]
state["pr"] = {"number": 61, "url": "https://github.com/acme/uat37/pull/61",
               "headRefOid": tip, "headRefName": "story/5-9", "baseRefName": "staging",
               "state": "MERGED", "mergedAt": merged, "title": "5-9: readiness"}
state.setdefault("checks", {})[tip] = [
    {"name": "factory-quality", "status": "in_progress", "conclusion": None,
     "app": {"slug": "celestia-factory"}},
]
state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", tip, merged)
PY
for path in grades/readiness.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The records and their journal lines are written while the runner is down; `start-harness.sh`
# kills the running process and starts one that reads the journal from disk, so the seed is not
# a stray change and is not archived.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5901-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5901-session.txt" 2>&1
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5901-harness.txt"` prints `1`)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5901-restart.txt"` prints `1`)  
**And** the log holds no merge grade yet (verify: `python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("trigger") == "merge"))' "$FACTORY/grades/readiness.jsonl"` prints `0`)  

**When** one 60 s loop runs with the check still running and no Holdout result at the SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sleep 75
python3 - "$FACTORY/grades/readiness.jsonl" > "$RUN_DIR/evidence/tc-5901-early.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines()]
merges = [row for row in rows if row.get("trigger") == "merge"]
print("merge", len(merges))
PY
cat "$RUN_DIR/evidence/tc-5901-early.txt"
```  
**Then** no merge grade was written (verify: `grep -c '^merge 0$' "$RUN_DIR/evidence/tc-5901-early.txt"` prints `1`)  

**When** the check run completes green and both Holdout results land at the same SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
TIP=$(cat "$RUN_DIR/evidence/tc-5901-tip.txt")
python3 - "$FACTORY" "$UAT_GH_STATE" "$TIP" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
factory, state_path, tip = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
state = json.loads(state_path.read_text(encoding="utf-8"))
state.setdefault("checks", {})[tip] = [
    {"name": "factory-quality", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
]
state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
moment = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
rows = [
    {"id": f"0199a6f0-0591-7000-8000-00000000000{n}", "time": moment, "agent": "lab-1-validator",
     "kind": "holdout.result", "request_id": f"lab-1-validator:holdout:staging:{scenario}:{tip[:12]}",
     "target": "staging", "scenario_id": scenario, "sha": tip, "result": "pass"}
    for n, scenario in ((1, "HS-01"), (2, "HS-02"))
]
path = factory / "grades/staging-holdouts.jsonl"
path.parent.mkdir(parents=True, exist_ok=True)
with path.open("a", encoding="utf-8") as handle:
    handle.writelines(json.dumps(row) + "\n" for row in rows)
print("settled", tip)
PY
for path in grades/staging-holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The new Holdout results are journalled while the runner is down, for the same reason as the first seed.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5901-restart2.txt" 2>&1
for _ in $(seq 1 25); do
  python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("trigger") == "merge"))' \
    "$FACTORY/grades/readiness.jsonl" 2>/dev/null | grep -q 1 && break
  sleep 5
done
celestia records tail --record readiness --n 1 > "$RUN_DIR/evidence/tc-5901-readiness.json" 2>&1
python3 - "$RUN_DIR/evidence/tc-5901-readiness.json" > "$RUN_DIR/evidence/tc-5901-fields.txt" 2>&1 <<'PY'
import json, sys
record = json.load(open(sys.argv[1]))["data"]["records"][0]
print("grade", record["grade"])
print("trigger", record["trigger"])
print("previous", record.get("previous"))
print("merge_pr", record.get("merge_pr"))
print("failed", ",".join(record["failed_checks"]) or "none")
print("sha", record["sha"])
PY
cat "$RUN_DIR/evidence/tc-5901-fields.txt"
```  
**Then** the runner restarted over the home with the new results journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5901-restart2.txt"` prints `1`)  
**And** exactly one merge grade is on file (verify: `python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("trigger") == "merge"))' "$FACTORY/grades/readiness.jsonl"` prints `1`)  
**And** the grade is `gold` (verify: `grep -c '^grade gold$' "$RUN_DIR/evidence/tc-5901-fields.txt"` prints `1`)  
**And** the record names the last grade and the merge PR (verify: `grep -c '^previous silver$' "$RUN_DIR/evidence/tc-5901-fields.txt"` prints `1` and `grep -c '^merge_pr 61$' "$RUN_DIR/evidence/tc-5901-fields.txt"` prints `1`)  
**And** no check failed (verify: `grep -c '^failed none$' "$RUN_DIR/evidence/tc-5901-fields.txt"` prints `1`)  
**And** the record names the graded tip (verify: `grep -c "^sha $(cat "$RUN_DIR/evidence/tc-5901-tip.txt")$" "$RUN_DIR/evidence/tc-5901-fields.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5901
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
