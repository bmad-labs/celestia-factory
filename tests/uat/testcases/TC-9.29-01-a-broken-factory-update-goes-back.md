# TC-9.29-01: A broken Factory update goes back to the last good one

Proves Story 9.29: launchd starts the runner through its launcher; an update that does not run is replaced by the last good
one with one health problem, one Escalation and one item for the Operations Director; the bad update is not installed again; a
repair clears it; two updates are at least 60 minutes apart; an update that does not load is never installed.

**Status**: PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-04/`). `running` then also listed the runner of another Factory
home in the guest; the case now reads the scratch home only, and `tc-9291-runner-end.err.log` shows which tree ran.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` with
`UAT_REAL_LAUNCHD=1`. launchd is the real one of the guest, with the scratch job `dev.celestia.acme-uat37.runner`.

**Harness gate**: Control YES: the case pushes each update to the scratch `main`, and the real runner, launcher and launchd act.
Observation YES: `launchctl`, `ps`, the files in `registry/` and the stand-in's call log are read, not the runner's report.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-9.29-01: bad update, way back, repair, interval, tree that does not load

**Priority**: Critical
**Design Ref**: `04-egress-api/macos-host.md` "The launcher and the last good runtime"; AD-1, AD-9, FR-25, FR-27

**Given** a runner that launchd started through the launcher, and that completed one loop  
```bash
export RUN_DIR UAT_REAL_LAUNCHD=1
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"; E="$RUN_DIR/evidence"; mkdir -p "$E"
W="$PROJECT_ROOT/tests/uat/harness/wait_until.sh"
"$HARNESS/start-harness.sh" fresh > "$E/tc-9291-harness.txt" 2>&1
. "$HARNESS/env.sh"
R="$FACTORY_HOME/registry"; JOB="gui/$(id -u)/dev.celestia.acme-uat37.runner"
SCRATCH=/tmp/cfuat-37/scratch-change; APP=.factory-runtime/celestia/apps/runner_app.py; TOML=.factory-runtime/config/factory.toml
tree() { git --git-dir "$UAT_ORIGIN" rev-parse main:.factory-runtime; }
deployed() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$R/runtime.json"; }
running() { ps -axo command | grep -o '/cfuat-37/home/runtime/[0-9a-f]*/celestia/apps/runner_app.py' | sort -u | cut -d/ -f5; }
A=$(tree)
"$W" 240 3 -- grep -qx "$A" "$R/runtime-good"
launchctl print "$JOB" > "$E/tc-9291-job.txt"
echo "A=$A running=$(running)" | tee "$E/tc-9291-a.txt"
```  
**Then** the job holds the launcher and the runner runs tree A (verify: `grep -c 'celestia-runner' "$E/tc-9291-job.txt"` prints `1` or more, and both values in `tc-9291-a.txt` are equal)  

**When** an update reaches `main` that passes the start check and ends at each real start, together with a changed setting file  
```bash
git --git-dir "$UAT_ORIGIN" show "main:$APP" > /tmp/cfuat-37/app-good.py
git --git-dir "$UAT_ORIGIN" show "main:$TOML" > /tmp/cfuat-37/toml-1
python3 - <<'PY'
import pathlib
text = pathlib.Path("/tmp/cfuat-37/app-good.py").read_text()
mark = 'if __name__ == "__main__":\n'
assert text.count(mark) == 1
bad = text.replace(mark, mark + '    if "--check" not in sys.argv:\n        raise SystemExit("uat: this update does not run")\n')
pathlib.Path("/tmp/cfuat-37/app-bad.py").write_text(bad)
PY
{ cat /tmp/cfuat-37/toml-1; echo '# uat change 1'; } > /tmp/cfuat-37/toml-2
"$HARNESS/push-factory-change.sh" main "Make the runner faster" "$APP=/tmp/cfuat-37/app-bad.py" "$TOML=/tmp/cfuat-37/toml-2" > /dev/null
B=$(tree)
"$W" 420 3 -- grep -qx "$B" "$R/runtime-returned"
"$W" 240 3 -- grep -q runtime-returned "$R/health.json"
"$W" 120 3 -- grep -q "$B" "$FACTORY_HOME/gate/state/.factory/agents/operations-director/inbox.jsonl"
L=$(grep -c '"--limit", "100"' "$UAT_GH_LOG")
"$W" 240 5 -- sh -c 'test "$(grep -c "\"--limit\", \"100\"" "$1")" -ge "$2"' _ "$UAT_GH_LOG" "$((L + 2))"
cp "$R/health.json" "$E/tc-9291-health.json"; cp "$UAT_GH_STATE" "$E/tc-9291-gh-state.json"
cp "$FACTORY_HOME/gate/state/.factory/agents/operations-director/inbox.jsonl" "$E/tc-9291-inbox.jsonl"
cp "$FACTORY_HOME/logs/runner.err.log" "$E/tc-9291-runner.err.log"
{ echo "B=$B deployed=$(deployed) running=$(running) A=$A"
  echo "failed_starts=$(grep -c 'uat: this update does not run' "$E/tc-9291-runner.err.log")"
  python3 -c 'import json,sys; print("issues", [i["title"] for i in json.load(open(sys.argv[1])).get("issues", [])])' "$UAT_GH_STATE"
  echo "director_items=$(grep -c runtime-returned "$E/tc-9291-inbox.jsonl")"; } | tee "$E/tc-9291-b.txt"
```  
**Then** `deployed` and `running` both name A after two more loops, although `main` holds B (verify: the first line of `tc-9291-b.txt`)  
**And** the bad update started exactly three times (verify: `tc-9291-b.txt` holds `failed_starts=3`)  
**And** one Escalation issue and one item for the Operations Director exist (verify: `issues` has one title, `director_items=1`)  

**When** a repair reaches `main`  
```bash
{ cat /tmp/cfuat-37/toml-1; echo '# uat change 2'; } > /tmp/cfuat-37/toml-3
"$HARNESS/push-factory-change.sh" main "Repair the runner" "$APP=/tmp/cfuat-37/app-good.py" "$TOML=/tmp/cfuat-37/toml-3" > /dev/null
C=$(tree)
"$W" 420 3 -- grep -qx "$C" "$R/runtime-good"
"$W" 120 3 -- sh -c '! grep -q runtime-returned "$1"' _ "$R/health.json"
echo "C=$C deployed=$(deployed) running=$(running) returned_file=$(test -e "$R/runtime-returned"; echo $?)" | tee "$E/tc-9291-c.txt"
```  
**Then** C is deployed and runs, and the mark and the health problem are gone (verify: all three SHAs in `tc-9291-c.txt` are equal, and `returned_file=1`)  

**When** a second update with no setting change arrives inside the hour, and then the hour is over  
```bash
echo "notes" > /tmp/cfuat-37/note
"$HARNESS/push-factory-change.sh" main "Add a note" ".factory-runtime/NOTE.md=/tmp/cfuat-37/note" > /dev/null
D=$(tree)
L=$(grep -c '"--limit", "100"' "$UAT_GH_LOG")
"$W" 300 5 -- sh -c 'test "$(grep -c "\"--limit\", \"100\"" "$1")" -ge "$2"' _ "$UAT_GH_LOG" "$((L + 2))"
echo "inside the hour: deployed_is_C=$([ "$(deployed)" = "$C" ]; echo $?)" | tee "$E/tc-9291-d.txt"
python3 - "$R/runtime.json" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
record = json.load(open(sys.argv[1]))
record["deployed_at"] = (datetime.now(UTC) - timedelta(minutes=61)).strftime("%Y-%m-%dT%H:%M:%SZ")
json.dump(record, open(sys.argv[1], "w"), indent=2)
PY
"$W" 420 3 -- grep -qx "$D" "$R/runtime-good"
echo "after the hour: deployed_is_D=$([ "$(deployed)" = "$D" ]; echo $?)" | tee -a "$E/tc-9291-d.txt"
```  
**Then** the update waits, then runs (verify: both values in `tc-9291-d.txt` are `0`)  

**When** an update reaches `main` that does not load  
```bash
echo 'import module_that_does_not_exist' | cat - /tmp/cfuat-37/app-good.py > /tmp/cfuat-37/app-broken.py
{ cat /tmp/cfuat-37/toml-1; echo '# uat change 3'; } > /tmp/cfuat-37/toml-4
"$HARNESS/push-factory-change.sh" main "Break the import" "$APP=/tmp/cfuat-37/app-broken.py" "$TOML=/tmp/cfuat-37/toml-4" > /dev/null
"$W" 360 5 -- grep -q 'module_that_does_not_exist' "$R/health.json"
cp "$R/health.json" "$E/tc-9291-health-e.json"
echo "deployed_is_D=$([ "$(deployed)" = "$D" ]; echo $?) running_is_D=$([ "$(running)" = "$D" ]; echo $?)" | tee "$E/tc-9291-e.txt"
```  
**Then** D still runs and the health problem names the error (verify: both values in `tc-9291-e.txt` are `0`)  

**Cleanup**:
```bash
cp "$FACTORY_HOME/logs/runner.err.log" "$E/tc-9291-runner-end.err.log"
"$HARNESS/stop-harness.sh"
launchctl print "$JOB" > /dev/null 2>&1; echo "job_gone=$?"   # 113: the scratch job is gone
```
