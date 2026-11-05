# TC-5.9-04: A second loop at the same tip writes nothing

Proves Story 5.9 acceptance criterion 2's repeat clause (`epics.md:1654-1656`,
`02-factory-records/grade.readiness.md`, D1, FR-32): one tip gets one `grade.readiness`, and the next
60 s loop reads no PR and appends no second record, because the record id `runner:readiness:merge:<sha12>`
already answers.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in `gh`
answers `commits/<sha>/pulls` from `gh-state.json`'s `commit_pulls` and the SHA's check runs from its
`checks` map, and logs every call to `$UAT_GH_LOG`. Two ticks of the runner's 60 s loop run on the same
tip.

**Harness gate**: Control YES — the case drives the real runner's loop, the real `celestia` CLI and a
scratch `git` origin, all on the VM; no desktop click is needed. Observation YES — it reads
`grades/readiness.jsonl` and the stand-in `gh` call log, never the product's own report. Verdict:
Runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.9-04: the repeat at one tip appends no second record

**Priority**: High
**Design Ref**: `modules/delivery/usecases/grade_readiness_usecase.py` `execute_loop` and `_request_id`;
`02-factory-records/grade.readiness.md` "Writer repeats a `request_id`"; D1; FR-32

**Given** a harness home, a `silver` grade on file, and one settled Gold-ready `staging` tip  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5904-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5904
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
printf 'name: quality\n' > "$SCRATCH/.github/workflows/ci.yml"
printf '# review the diff\n' > "$SCRATCH/.github/pull_request_template.md"
printf 'app_start_command = "npm run dev"\n' > "$SCRATCH/.factory-runtime/config/factory.toml"
printf 'node_modules\n' > "$SCRATCH/.gitignore"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-9: one Gold tip"
git -C "$SCRATCH" push -q origin staging
TIP=$(git -C "$SCRATCH" rev-parse HEAD)
printf '%s' "$TIP" > "$RUN_DIR/evidence/tc-5904-tip.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" "$TIP" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
factory, state_path, tip = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "grades").mkdir(parents=True, exist_ok=True)
(factory / "grades/readiness.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0594-7000-8000-000000000001", "time": "2026-11-05T09:30:00Z",
    "agent": "runner", "kind": "grade.readiness",
    "request_id": "seed:readiness:start:" + tip[:12],
    "sha": tip, "grade": "silver", "trigger": "start",
    "failed_checks": ["ci-green", "holdouts-on-staging"],
}) + "\n", encoding="utf-8")
moment = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
(factory / "grades/staging-holdouts.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0594-7000-8000-000000000002", "time": moment, "agent": "lab-1-validator",
    "kind": "holdout.result", "request_id": f"seed:holdout:staging:HS-01:{tip[:12]}",
    "target": "staging", "scenario_id": "HS-01", "sha": tip, "result": "pass",
}) + "\n", encoding="utf-8")
state = json.loads(state_path.read_text(encoding="utf-8"))
state.setdefault("commit_pulls", {})[tip] = [
    {"number": 64, "merged_at": moment, "base": {"ref": "staging"}}
]
state["pr"] = {"number": 64, "url": "https://github.com/acme/uat37/pull/64",
               "headRefOid": tip, "headRefName": "story/5-9", "baseRefName": "staging",
               "state": "MERGED", "mergedAt": moment, "title": "5-9: one Gold tip"}
state.setdefault("checks", {})[tip] = [
    {"name": "factory-quality", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
]
state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", tip)
PY
for path in grades/readiness.jsonl grades/staging-holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The records and their journal lines are written while the runner is down; `start-harness.sh`
# kills the running process and starts one that reads the journal from disk, so the seed is not
# a stray change and is not archived.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5904-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5904-session.txt" 2>&1
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5904-harness.txt"` prints `1`)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5904-restart.txt"` prints `1`)  
**And** the log holds no merge grade yet (verify: `python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("trigger") == "merge"))' "$FACTORY/grades/readiness.jsonl"` prints `0`)  

**When** one 60 s loop grades the tip  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
TIP=$(cat "$RUN_DIR/evidence/tc-5904-tip.txt")
for _ in $(seq 1 25); do
  python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("trigger") == "merge"))' \
    "$FACTORY/grades/readiness.jsonl" 2>/dev/null | grep -q 1 && break
  sleep 5
done
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-5904-first.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in (pathlib.Path(sys.argv[1]) / "grades/readiness.jsonl").read_text().splitlines()]
merges = [row for row in rows if row.get("trigger") == "merge"]
print("total", len(rows))
print("merge", len(merges))
print("id", merges[-1]["request_id"] if merges else "none")
PY
cat "$RUN_DIR/evidence/tc-5904-first.txt"
```  
**Then** one merge grade is on file (verify: `grep -c '^merge 1$' "$RUN_DIR/evidence/tc-5904-first.txt"` prints `1`)  
**And** the record id names the tip (verify: `grep -c "^id runner:readiness:merge:$(cut -c1-12 "$RUN_DIR/evidence/tc-5904-tip.txt")$" "$RUN_DIR/evidence/tc-5904-first.txt"` prints `1`)  

**When** a second 60 s loop runs on the same tip  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
TIP=$(cat "$RUN_DIR/evidence/tc-5904-tip.txt")
sleep 75
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-5904-again.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in (pathlib.Path(sys.argv[1]) / "grades/readiness.jsonl").read_text().splitlines()]
merges = [row for row in rows if row.get("trigger") == "merge"]
print("total", len(rows))
print("merge", len(merges))
PY
grep -c "/commits/$TIP/pulls" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-5904-lookups.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5904-again.txt" "$RUN_DIR/evidence/tc-5904-lookups.txt"
```  
**Then** the log still holds one merge grade (verify: `grep -c '^merge 1$' "$RUN_DIR/evidence/tc-5904-again.txt"` prints `1`)  
**And** the whole log holds two records: the start grade and the one merge grade (verify: `grep -c '^total 2$' "$RUN_DIR/evidence/tc-5904-again.txt"` prints `1`)  
**And** the loop read the tip's PR once in total (verify: `grep -c '^1$' "$RUN_DIR/evidence/tc-5904-lookups.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5904
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
