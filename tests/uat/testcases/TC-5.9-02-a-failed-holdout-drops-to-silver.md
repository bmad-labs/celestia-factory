# TC-5.9-02: A failed Holdout drops `staging` to Silver and wakes the DM

Proves Story 5.9 acceptance criteria 2 and 3 (`epics.md:1654-1659`,
`02-factory-records/grade.readiness.md`, `02-factory-records/inbox.item.md`, D2, D5, FR-32): one settled
`staging` tip with a passing check run and one failed Holdout result writes `grade.readiness` `silver`
with `previous: gold` and names `holdouts-on-staging`, and the drop puts exactly one `notice` item in the
Delivery Manager's `inbox.jsonl`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in `gh`
answers `commits/<sha>/pulls` from `gh-state.json`'s `commit_pulls` and the SHA's check runs from its
`checks` map. The case pushes a real commit to the stand-in `origin`'s `staging` and seeds the App
Validator's `grades/staging-holdouts.jsonl`. One tick of the runner's 60 s loop carries the grade and the
notice.

**Harness gate**: Control YES — the case drives the real runner's loop, the real `celestia` CLI and a
scratch `git` origin, all on the VM; no desktop click is needed. Observation YES — it reads
`grades/readiness.jsonl` and the DM's `agents/delivery-manager/inbox.jsonl`, never the product's own
report. Verdict: Runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.9-02: a failed Scenario writes Silver and one DM notice

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/grade_readiness_usecase.py` `_write` and `_wake_drop`;
`shared/domain/rules/readiness_grade.py` `dropped`; `shared/domain/rules/inbox.py` `notice`;
`shared/domain/rules/staging_readiness.py` `holdouts_pass`; `02-factory-records/grade.readiness.md`;
D5; FR-32

**Given** a harness home, a start grade of `gold` on file, and a new `staging` tip whose check run is green and whose `HS-02` result is `fail`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5902-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-5902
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
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-9: lower the checkout"
git -C "$SCRATCH" push -q origin staging
TIP=$(git -C "$SCRATCH" rev-parse HEAD)
printf '%s' "$TIP" > "$RUN_DIR/evidence/tc-5902-tip.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" "$TIP" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
factory, state_path, tip = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "grades").mkdir(parents=True, exist_ok=True)
(factory / "grades/readiness.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0592-7000-8000-000000000001", "time": "2026-11-05T09:10:00Z",
    "agent": "runner", "kind": "grade.readiness",
    "request_id": "seed:readiness:start:" + tip[:12],
    "sha": tip, "grade": "gold", "trigger": "start", "failed_checks": [],
}) + "\n", encoding="utf-8")
moment = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
rows = [
    {"id": "0199a6f0-0592-7000-8000-000000000002", "time": moment, "agent": "lab-1-validator",
     "kind": "holdout.result", "request_id": f"seed:holdout:staging:HS-01:{tip[:12]}",
     "target": "staging", "scenario_id": "HS-01", "sha": tip, "result": "pass"},
    {"id": "0199a6f0-0592-7000-8000-000000000003", "time": moment, "agent": "lab-1-validator",
     "kind": "holdout.result", "request_id": f"seed:holdout:staging:HS-02:{tip[:12]}",
     "target": "staging", "scenario_id": "HS-02", "sha": tip, "result": "fail"},
]
(factory / "grades/staging-holdouts.jsonl").write_text(
    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
)
state = json.loads(state_path.read_text(encoding="utf-8"))
state.setdefault("commit_pulls", {})[tip] = [
    {"number": 62, "merged_at": moment, "base": {"ref": "staging"}}
]
state["pr"] = {"number": 62, "url": "https://github.com/acme/uat37/pull/62",
               "headRefOid": tip, "headRefName": "story/5-9", "baseRefName": "staging",
               "state": "MERGED", "mergedAt": moment, "title": "5-9: lower the checkout"}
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
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5902-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5902-session.txt" 2>&1
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5902-harness.txt"` prints `1`)  
**And** the runner restarted over the home with the seed journalled (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5902-restart.txt"` prints `1`)  

**When** one 60 s loop runs on the settled tip  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
TIP=$(cat "$RUN_DIR/evidence/tc-5902-tip.txt")
for _ in $(seq 1 25); do
  python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("trigger") == "merge"))' \
    "$FACTORY/grades/readiness.jsonl" 2>/dev/null | grep -q 1 && break
  sleep 5
done
celestia records tail --record readiness --n 1 > "$RUN_DIR/evidence/tc-5902-readiness.json" 2>&1
python3 - "$RUN_DIR/evidence/tc-5902-readiness.json" > "$RUN_DIR/evidence/tc-5902-fields.txt" 2>&1 <<'PY'
import json, sys
record = json.load(open(sys.argv[1]))["data"]["records"][0]
print("grade", record["grade"])
print("previous", record.get("previous"))
print("merge_pr", record.get("merge_pr"))
print("failed", ",".join(record["failed_checks"]) or "none")
print("sha", record["sha"])
PY
INBOX="$FACTORY/agents/delivery-manager/inbox.jsonl"
for _ in $(seq 1 20); do
  test -s "$INBOX" && break
  sleep 5
done
python3 - "$INBOX" > "$RUN_DIR/evidence/tc-5902-items.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines()]
items = [row for row in rows if row.get("kind") == "inbox.item" and row.get("item") == "notice"]
print("notice", len(items))
for item in items:
    print("to", item["to"])
    print("ref", item["ref"])
    print("summary", item["summary"])
PY
cat "$RUN_DIR/evidence/tc-5902-fields.txt" "$RUN_DIR/evidence/tc-5902-items.txt"
```  
**Then** the merge grade is `silver` (verify: `grep -c '^grade silver$' "$RUN_DIR/evidence/tc-5902-fields.txt"` prints `1`)  
**And** the record names `previous: gold` and the merge PR (verify: `grep -c '^previous gold$' "$RUN_DIR/evidence/tc-5902-fields.txt"` prints `1` and `grep -c '^merge_pr 62$' "$RUN_DIR/evidence/tc-5902-fields.txt"` prints `1`)  
**And** the record names the failed Holdout check (verify: `grep -c '^failed holdouts-on-staging$' "$RUN_DIR/evidence/tc-5902-fields.txt"` prints `1`)  
**And** the DM's inbox holds exactly one `notice` (verify: `grep -c '^notice 1$' "$RUN_DIR/evidence/tc-5902-items.txt"` prints `1`)  
**And** the notice is the DM's (verify: `grep -c '^to delivery-manager$' "$RUN_DIR/evidence/tc-5902-items.txt"` prints `1`)  
**And** the notice names the drop, the PR and the fix ask (verify: `grep -c 'Readiness dropped from gold to silver after PR 62 merged at' "$RUN_DIR/evidence/tc-5902-items.txt"` prints `1` and `grep -c 'Ask the PO for a fix Story at the front of the build order.' "$RUN_DIR/evidence/tc-5902-items.txt"` prints `1`)  
**And** the notice points at the grade record (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1]))["data"]["records"][0]; print(sum(1 for l in open(sys.argv[2]) if json.loads(l).get("ref") == r["id"]))' "$RUN_DIR/evidence/tc-5902-readiness.json" "$INBOX"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-5902
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
